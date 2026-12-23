"""Run the agent in dev mode with a minimal web page for debugging it.

uv run web/dev.py
"""

import asyncio
import json
import os
import subprocess
import threading
import uuid
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from a2a.types import TaskState
from livekit.agents.a2a import AgentClient, AgentThreadGrant, Credentials
from livekit.agents.storage import SQLiteStorage

# Importing the agent also loads .env.local
from agent import server as agent_server

# Run `lk` on the API key in .env.local. Its default, a short-lived token, doesn't work
# with AgentDBStorage yet.
os.environ["LIVEKIT_LEGACY_AUTH"] = "1"

PORT = int(os.getenv("PORT", "3000"))
INDEX = Path(__file__).with_name("index.html")

# The deployment to run the agent under, separate from production. The name is fixed so that
# other things, such as a phone number's dispatch rule, can reach the agent too. If teammates
# share your project, each set their own LIVEKIT_AGENT_DEPLOYMENT.
DEPLOYMENT = os.getenv("LIVEKIT_AGENT_DEPLOYMENT", "dev")

# The endpoint name of the a2a_session in agent.py
TEXT_ENDPOINT = "chat"

# AgentDB lists threads by scope, so the page only shows the threads it created
SCOPE = "web-debug"

# Must be the storage the agent reads. An AgentServer without one uses SQLiteStorage().
threads = (agent_server.storage or SQLiteStorage()).threads


async def list_threads() -> list[dict]:
    """The page's threads, newest first."""
    found, page_token = [], None
    while True:
        page = await threads.list_threads(scope=SCOPE, page_token=page_token)
        found += page.threads
        page_token = page.next_page_token
        if not page_token:
            break
    found.sort(key=lambda t: t.created_at, reverse=True)
    return [{"threadId": t.thread_id, "createdAt": t.created_at} for t in found]


async def create_thread() -> str:
    return (await threads.create_thread(scope=SCOPE)).thread_id


async def get_messages(thread_id: str) -> list[dict]:
    """What the user and the agent said in a thread, by voice or text."""
    messages, after = [], None
    while True:
        page = await threads.get_thread_items(thread_id, after=after)
        for entry in page.items:
            item = entry.item
            if item.type == "message" and item.role in ("user", "assistant"):
                messages.append({"role": item.role, "text": item.text_content or ""})
        after = page.after
        if not after:
            return messages


async def send_text(thread_id: str | None, text: str) -> dict:
    """Run one turn on the agent's text endpoint, which LiveKit Cloud routes to `lk agent dev`."""
    thread_id = thread_id or await create_thread()
    base = os.environ["LIVEKIT_URL"].replace("ws", "http", 1).rstrip("/")
    agent_name = agent_server._config.agent_name
    credentials = Credentials(
        os.environ["LIVEKIT_API_KEY"], os.environ["LIVEKIT_API_SECRET"]
    )
    client = AgentClient(
        f"{base}/agents/{agent_name}/{DEPLOYMENT}/{TEXT_ENDPOINT}",
        token=credentials.thread_grant_token(
            AgentThreadGrant(thread_ids=[thread_id], read=True, write=True)
        ),
    )
    try:
        reply = await client.send(text, thread_id=thread_id)
        updates = [update async for update in reply]
    finally:
        await client.aclose()
    if not updates or updates[-1].state != TaskState.TASK_STATE_COMPLETED:
        raise RuntimeError(f"The agent didn't complete the turn: {updates[-1:]}")
    return {"threadId": thread_id, "text": updates[-1].text}


def chat(request: dict) -> dict:
    return asyncio.run(send_text(request["threadId"], request["text"]))


def create_session(thread_id: str | None) -> dict:
    """Vend a token that dispatches the agent to a new thread, or to an existing one."""
    room = f"debug-{uuid.uuid4().hex[:8]}"
    thread_id = thread_id or asyncio.run(create_thread())
    # The CLI signs the token so that it uses the same project and credentials as
    # `lk agent dev`.
    result = subprocess.run(
        [
            *("lk", "token", "create", "--json", "--join"),
            *("--room", room, "--identity", "debug-user"),
            *("--agent", agent_server._config.agent_name),
            *("--deployment", DEPLOYMENT, "--thread-id", thread_id),
        ],
        stdout=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        text=True,
        check=True,
    )
    token = json.loads(result.stdout)
    return {
        "serverUrl": token["project_url"],
        "participantToken": token["access_token"],
        "room": room,
        "threadId": thread_id,
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/":
            self.reply(200, "text/html; charset=utf-8", INDEX.read_bytes())
        elif self.path == "/threads":
            self.reply_json(lambda: asyncio.run(list_threads()))
        elif self.path.startswith("/threads/"):
            thread_id = self.path.removeprefix("/threads/")
            self.reply_json(lambda: asyncio.run(get_messages(thread_id)))
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/token":
            self.reply_json(lambda: create_session(json.loads(raw)["threadId"]))
        elif self.path == "/chat":
            self.reply_json(lambda: chat(json.loads(raw)))
        else:
            self.send_error(404)

    def reply_json(self, handle: Callable[[], object]) -> None:
        try:
            status, body = 200, handle()
        except Exception as e:
            status, body = 500, {"error": str(e)}
        self.reply(status, "application/json", json.dumps(body).encode())

    def reply(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass  # Keep the terminal for the agent's logs


def main() -> None:
    # Local only: anyone who can reach this server can get a token
    web = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    agent = subprocess.Popen(["lk", "agent", "dev", "--deployment", DEPLOYMENT])
    url = f"http://localhost:{PORT}"
    print(f"Debug page: {url}", flush=True)
    webbrowser.open(url)

    try:
        agent.wait()
    except KeyboardInterrupt:
        agent.wait()  # Ctrl+C reaches the agent too, so let it shut down


if __name__ == "__main__":
    main()
