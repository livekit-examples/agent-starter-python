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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from livekit.agents.storage import SQLiteStorage

# Importing the agent also loads .env.local
from agent import server as agent_server

PORT = int(os.getenv("PORT", "3000"))
INDEX = Path(__file__).with_name("index.html")

# A private deployment name, so sessions from this page only reach this agent
DEPLOYMENT = f"dev-{uuid.uuid4().hex[:8]}"


async def create_thread() -> str:
    # Must be the storage the agent reads. An AgentServer without one uses SQLiteStorage().
    storage = agent_server.storage or SQLiteStorage()
    return (await storage.threads.create_thread()).thread_id


def create_session() -> dict:
    """Start a new thread and vend a token that dispatches the agent to it."""
    room = f"debug-{uuid.uuid4().hex[:8]}"
    thread_id = asyncio.run(create_thread())
    # The CLI signs the token so that it uses the same project and credentials as
    # `lk agent dev`, whether or not you have an API key.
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
        if self.path != "/":
            self.send_error(404)
            return
        self.reply(200, "text/html; charset=utf-8", INDEX.read_bytes())

    def do_POST(self) -> None:
        if self.path != "/token":
            self.send_error(404)
            return
        try:
            status, body = 200, create_session()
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
