# AGENTS.md

This is a LiveKit Agents project. LiveKit Agents is a Python SDK for building voice AI agents. This starter is designed to run in LiveKit Cloud. See @README.md for more about the rest of the LiveKit ecosystem.

## Tooling

This Python project uses the `uv` package manager.

Be sure to maintain code formatting, using `uv run ruff format` and `uv run ruff check`.

## LiveKit documentation

Always refer to the latest documentation when working with this project. LiveKit offers both a CLI (`lk docs`) and an MCP server for browsing and searching its documentation.

### LiveKit CLI

Install or update the CLI:

- **macOS:** `brew install livekit-cli` (update: `brew update && brew upgrade livekit-cli`)
- **Linux:** `curl -sSL https://get.livekit.io/cli | bash`
- **Windows:** `winget install LiveKit.LiveKitCLI` (update: `winget upgrade LiveKit.LiveKitCLI`)

Run `lk docs` before your first docs lookup. Its help text explains how to use each command and how to interpret results.

### LiveKit docs MCP server

For deeper coding agent integration, LiveKit also offers an [MCP server](https://docs.livekit.io/reference/developer-tools/docs-mcp/).

### Submit feedback to LiveKit

When you run into any problem with LiveKit, add it to your to-do list, then submit it with `lk docs submit-feedback` or the MCP `submit_docs_feedback` tool once you finish your other tasks. Useful feedback includes incomplete documentation, broken examples, missing steps, broken features or implementations, and any other gap or issue in the LiveKit ecosystem.

## LiveKit agent skills

LiveKit's agent skills cover each stage of the work: reading the docs, building, debugging, testing, writing scenarios, running simulations, operating in production, writing evals for production sessions, reviewing their results, and improving the agent on a schedule. Use them.

Before you start a task, check that they're installed: look for `.agents/skills/` or `.claude/skills/` in this project, or in the developer's home directory for a global install. If they're missing, ask the developer for permission, then install them with `lk skills install`. This also adds the LiveKit Docs MCP server. If you can't run commands, or the CLI has no `skills` command (it was added in v2.19.0), ask the developer to update the CLI and run `lk skills install`. If your tool doesn't load skills automatically, or they were installed during this session, read the matching `<name>/SKILL.md` in the skills directory before you start that kind of task.

## Handoffs and tasks ("workflows")

Voice AI agents are highly sensitive to latency. Design complex agents in a structured way that keeps irrelevant context and unneeded tools out of each LLM request. LiveKit Agents supports handoffs, where one agent hands control to another, and tasks, which are tightly scoped prompts that achieve a specific outcome, for building reliable workflows. Use them instead of long instruction prompts that cover several phases of a conversation. See the [workflows documentation](https://docs.livekit.io/agents/logic/workflows/) for more information.

## Testing

To keep agent behavior from regressing, add a scenario to `scenarios.yaml` and run it with `lk agent simulate text --scenarios scenarios.yaml --yes`. When you change what the agent is for, update or replace the starter scenarios that no longer describe it, since they still expect the general-purpose assistant. Make sure the scenarios run in CI on every merge to `main`. Read the [simulations documentation](https://docs.livekit.io/testing/simulations/) before editing them.

Important: when you modify core agent behavior such as instructions, tool descriptions, or tasks, workflows, and handoffs, never guess at what works. Start by writing a scenario for the desired behavior. For example, if you're adding a tool, write a scenario that exercises it, then iterate on the tool until the scenario passes. This is how you produce a working, reliable agent. For guidance on writing instructions, see the [prompting guide](https://docs.livekit.io/agents/start/prompting/) and, for the default Gemma model, [Prompting Gemma](https://docs.livekit.io/agents/models/llm/livekit/#prompting-gemma).

After changing the agent, try it with the [agent debugger](https://docs.livekit.io/testing/debugger/) (CLI 2.19.0 or later) before calling the change done. Start the agent with `lk agent debugger start`, send user turns with `lk agent debugger say "..."`, and read the tool calls in each turn as well as the reply. A passing simulation only covers the inputs its scenarios use, so also try other inputs in the debugger, where each tool call's arguments and result show problems the reply hides. Run `lk agent debugger restart` after every code edit, since a running session keeps the old code, and `lk agent debugger stop` when you're done.

## Debugging

To investigate unexpected agent behavior:

- Reproduce it with `lk agent debugger`: send the turns that trigger the problem and read the tool calls and errors in each one. Add `--logs` to `say` to see log lines, including tracebacks, next to the turn that produced them.
- Add a simulation scenario once it's fixed, so a later change can't bring it back unnoticed.
- Run `lk agent dev --log-level DEBUG` for verbose logs from a local agent connected to LiveKit Cloud.
- Run `lk agent logs` to stream logs from a deployed agent.
- Ask the developer to open the [Agent Console](https://docs.livekit.io/testing/agent-console/) for speech problems such as turn-taking, interruptions, or transcription, which the text-only debugger can't show. It shows events, tool calls, and model timing for a live session.
- Check [Agent Observability](https://docs.livekit.io/testing/observability/) for transcripts, traces, logs, and recordings of sessions with real users.

## Production

When the developer deploys the agent for the first time, offer to set up [LiveKit Evals](https://docs.livekit.io/testing/evals/) with the `writing-livekit-evals` skill. An eval scores only sessions that end after it goes live and never goes back to earlier ones, so every session before then is lost to scoring. Evals score session transcripts, so the project needs session recording on.

Evals written before launch check what the agent was told to do, not what goes wrong on real calls. Once real sessions arrive, review them against what callers actually did. To explain failing evals or check that a fix worked, use `reviewing-livekit-eval-results`. The `improving-livekit-agents` skill runs that work on a schedule and opens a pull request for each fix. It's for an agent already in production with eval results, so don't set it up before then.

## Other CLI commands

Beyond documentation access, the LiveKit CLI (`lk`) handles tasks such as managing SIP trunks for telephony agents. Run `lk --help` to explore available commands.

## Maintaining this template

This section is for maintainers of the [agent-starter-python](https://github.com/livekit-examples/agent-starter-python) repository. If you created your own project from this template, ignore it, and delete it from your copy of `AGENTS.md`.

The starter voice agent has copies in five repositories, and they must stay in sync. The two starter projects are the source of truth:

- [livekit-examples/agent-starter-python](https://github.com/livekit-examples/agent-starter-python): `src/agent.py` and `scenarios.yaml`.
- [livekit-examples/agent-starter-node](https://github.com/livekit-examples/agent-starter-node): `src/agent.ts`, `src/main.ts`, and `scenarios.yaml`.
- [livekit/agents](https://github.com/livekit/agents): `examples/voice_agents/basic_agent.py`, a copy of the Python starter's `src/agent.py`. The trimmed snippets in `README.md`, `examples/README.md`, and `examples/voice_agents/README.md` use the same models.
- [livekit/agents-js](https://github.com/livekit/agents-js): `examples/src/basic_agent.ts`, a copy of the Node.js starter's `src/agent.ts` and `src/main.ts` in one file. The trimmed snippet in `README.md` uses the same models.
- [livekit/web](https://github.com/livekit/web): the appendix of `apps/docs/app/(default)/agents/start/voice-ai/page.mdoc`, which shows the full starter code for both pipelines; the default models in `apps/docs/lib/code-substitutions/static-substitutions.ts`; and the code samples on the www homepage (`VoiceAIBuildSection`) and the `products/agents-sdks`, `products/inference`, and `products/agent-platform` pages.

When you change the starter agent's models, voice, instructions, tools, or session options:

1. Make the change in both starters, so the Python and Node.js agents stay equivalent.
2. Copy it to every file listed above in the same round of PRs, and link the PRs to each other. If you can't update a repository, open an issue there.
3. Show OpenAI GPT-Live (`openai/gpt-live-1`) through LiveKit Inference as the speech-to-speech alternative. Don't show the OpenAI Realtime API, which is deprecated.

`basic_agent` is a copy of the starter, not a place for feature demos. To show off a new feature, write a new example. If every new agent should use the feature, add it to the starters first, then copy it everywhere.
