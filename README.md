<a href="https://livekit.io/">
  <img src="./.github/assets/livekit-mark.png" alt="LiveKit logo" width="100" height="100">
</a>

# LiveKit Agents starter for Python

A starter project for building voice AI apps with [LiveKit Agents for Python](https://github.com/livekit/agents) and [LiveKit Cloud](https://cloud.livekit.io/).

## Getting started

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), which manages Python and the project's dependencies.

1. Install the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/) and sign in to LiveKit Cloud:

   - **macOS:** `brew install livekit-cli`
   - **Linux:** `curl -sSL https://get.livekit.io/cli | bash`
   - **Windows:** `winget install LiveKit.LiveKitCLI`

   Sign up for a free [LiveKit Cloud](https://cloud.livekit.io/) account if you don't have one, then link it to the CLI:

   ```console
   lk cloud auth
   ```

1. Create your project from this starter:

   ```console
   lk agent init my-agent --template agent-starter-python
   ```

1. Talk to your agent. Run it in your terminal and speak into your microphone:

   ```console
   cd my-agent
   lk agent console
   ```

   If you didn't let `lk agent init` install dependencies, run `uv sync` first.

## What's included

The starter includes:

- Kitt, a [voice AI assistant](https://docs.livekit.io/agents/start/voice-ai/) that helps people build with LiveKit, to extend and customize.
- [Delegation](https://docs.livekit.io/agents/logic/patterns/subagent-delegation/) to a second agent. Kitt sends LiveKit questions to a docs expert, which researches them with the [LiveKit Docs MCP server](https://docs.livekit.io/reference/developer-tools/docs-mcp/) in the background while the conversation continues.
- A voice pipeline built on [LiveKit Inference](https://docs.livekit.io/agents/models/inference/), which gives you access to [models](https://docs.livekit.io/agents/models/) from top labs with no extra configuration:
  - The default LLM is Gemma 4 31B, an open-weight model [hosted by LiveKit](https://docs.livekit.io/agents/models/llm/livekit/) and tuned for voice AI.
  - The default TTS is [Fish Audio S3 Pro](https://docs.livekit.io/agents/models/tts/fishaudio/), an expressive and cost-effective voice.
  - More than 50 other models are available from OpenAI, Cartesia, Deepgram, and other providers.
  - [Realtime models](https://docs.livekit.io/agents/models/realtime/) such as OpenAI GPT-Live. Many other models are available through the [plugin ecosystem](https://docs.livekit.io/agents/models/#plugins).
- [Expressive mode](https://docs.livekit.io/agents/models/tts/expressive/), on by default, so your agent's voice carries emotion and pacing that fit the conversation.
- [Keyterms](https://docs.livekit.io/agents/models/stt/keyterms/), on by default, so speech recognition gets your names, brands, and jargon right, including names it picks up during the conversation, like a caller's.
- [LiveKit Turn Detector](https://docs.livekit.io/agents/logic/turns/turn-detector/), which knows when the user has finished speaking, in 14 languages.
- [Adaptive interruption handling](https://docs.livekit.io/agents/logic/turns/adaptive-interruption-handling/), which tells a real interruption from an "uh-huh" or background noise, so your agent doesn't stop talking when it shouldn't.
- [Background voice cancellation](https://docs.livekit.io/transport/media/noise-cancellation/).
- Session transcripts, traces, and recordings from LiveKit [Agent Observability](https://docs.livekit.io/testing/observability/).
- [Simulations](https://docs.livekit.io/testing/simulations/) that test full conversations with your agent, run in CI on every merge to `main`.
- A `Dockerfile` for [deploying to LiveKit Cloud](https://docs.livekit.io/deploy/agents/).

The starter works with any [custom web or mobile frontend](https://docs.livekit.io/frontends/) or with [telephony](https://docs.livekit.io/telephony/).

## Run the agent

The `lk agent console`, `lk agent dev`, and `lk agent debugger` commands run your agent on your own machine. To talk to it in your terminal:

```console
lk agent console
```

To connect it to LiveKit Cloud so a frontend, a phone call, or the [Agent Console](https://docs.livekit.io/testing/agent-console/) can reach it:

```console
lk agent dev
```

To debug it in your browser, run it in dev mode along with a minimal local web page:

```console
uv run web/dev.py
```

Type to talk to the agent over its text endpoint, or start a voice session. Both save to the selected thread, so you can switch between them, and you can pick an earlier thread to resume it. The page and its token server are in [`web/`](web/), and are for local use only.

To let a coding agent or a script test it one text turn at a time, use the [agent debugger](https://docs.livekit.io/testing/debugger/). Each turn prints the agent's reply along with the tool calls and handoffs behind it:

```console
lk agent debugger start
lk agent debugger say "Hi, what can you do?"
lk agent debugger stop
```

In production, run the agent directly:

```console
uv run src/agent.py start
```

## Make it your own

- **Personality:** Kitt's instructions, LLM, and tools are in [`src/assistant.py`](src/assistant.py). Replace `ASSISTANT_INSTRUCTIONS` to give the agent a different role.
- **Voice:** The greeting, voice, speech recognition, and pronunciations are in [`src/agent.py`](src/agent.py), which runs the assistant over voice and text.
- **Output rules:** The standard rules for spoken and text replies are in [`src/prompts.py`](src/prompts.py). They work for any agent, so you can keep them when you replace Kitt.
- **Expertise:** The docs expert is in [`src/docs_expert.py`](src/docs_expert.py), with its own model, instructions, and tools. To make it an expert in something else, change its instructions and point it at another [MCP server](https://docs.livekit.io/agents/logic/tools/mcp/) or your own [tools](https://docs.livekit.io/agents/logic/tools/definition/). Then update when Kitt should ask it, in the `LiveKit questions` part of Kitt's instructions.
- **No delegation:** In `src/assistant.py`, remove the `tools` argument, the `LiveKit questions` section, and `WAITING_INSTRUCTIONS`. Then delete `src/docs_expert.py`.

## Frontends and telephony

Pair the agent with a prebuilt frontend starter, or add telephony:

| Platform | Link | Description |
|----------|----------|-------------|
| **Web** | [`livekit-examples/agent-starter-react`](https://github.com/livekit-examples/agent-starter-react) | Web voice AI assistant with React & Next.js |
| **iOS/macOS** | [`livekit-examples/agent-starter-swift`](https://github.com/livekit-examples/agent-starter-swift) | Native iOS, macOS, and visionOS voice AI assistant |
| **Flutter** | [`livekit-examples/agent-starter-flutter`](https://github.com/livekit-examples/agent-starter-flutter) | Cross-platform voice AI assistant app |
| **React Native** | [`livekit-examples/voice-assistant-react-native`](https://github.com/livekit-examples/voice-assistant-react-native) | Native mobile app with React Native & Expo |
| **Android** | [`livekit-examples/agent-starter-android`](https://github.com/livekit-examples/agent-starter-android) | Native Android app with Kotlin & Jetpack Compose |
| **Web Embed** | [`livekit-examples/agent-starter-embed`](https://github.com/livekit-examples/agent-starter-embed) | Voice AI widget for any website |
| **Telephony** | [Documentation](https://docs.livekit.io/telephony/) | Add inbound or outbound calling to your agent |

For more options, see the [frontend guide](https://docs.livekit.io/frontends/).

## Testing and debugging

Simulations run full multi-turn conversations between a simulated user and your agent on LiveKit Cloud, then judge each transcript. The scenarios live in [`scenarios.yaml`](scenarios.yaml). Run them locally with the CLI:

```console
lk agent simulate text --scenarios scenarios.yaml
```

The `Simulations` workflow in [`.github/workflows/simulations.yml`](.github/workflows/simulations.yml) runs the same file on every merge to `main`, and on demand from the Actions tab. It doesn't run on every pull request push because each run uses real inference. See the [simulations guide](https://docs.livekit.io/testing/simulations/) for how to write scenarios and read results.

To check a change turn by turn without a live session, use the [agent debugger](https://docs.livekit.io/testing/debugger/) shown in [Run the agent](#run-the-agent).

To debug a running agent, open it in the [Agent Console](https://docs.livekit.io/testing/agent-console/). It shows events, tool calls, and model timing as you talk to the agent. To stream logs from a deployed agent, run `lk agent logs`.

## Using coding agents

This project works with coding agents like [Claude Code](https://claude.com/product/claude-code), [Cursor](https://www.cursor.com/), and [Codex](https://openai.com/codex/).

**Agent skills.** Install LiveKit's [agent skills](https://docs.livekit.io/reference/developer-tools/agent-skills/), which teach your coding agent to build, debug, test, and deploy LiveKit agents:

```console
lk skills install
```

To get the latest skills, run `lk skills update`.

**`AGENTS.md`.** Teaches your coding agent LiveKit's best practices for workflows, handoffs, and testing, and has it check its changes with the [agent debugger](https://docs.livekit.io/testing/debugger/).

For more, see the [coding agents guide](https://docs.livekit.io/intro/coding-agents/).

## Using this template for your own project

After you create your own project from this template:

- **Commit `uv.lock`.** The template doesn't track it, but your project should, for reproducible builds. If you deploy to LiveKit Cloud, commit `livekit.toml` too.
- **Commit the agent skills** and `skills-lock.json`, if you installed them in the project.
- **Add repository secrets.** Add `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` as [repository secrets](https://docs.github.com/en/actions/how-tos/writing-workflows/choosing-what-your-workflow-does/using-secrets-in-github-actions) so the simulations can run in CI.

## Deploying to production

To deploy the agent to LiveKit Cloud, see the [deployment guide](https://docs.livekit.io/deploy/agents/).

### Set up evals when you deploy

[LiveKit Evals](https://docs.livekit.io/testing/evals/) score your agent's real sessions, so you can see how it does with real users. An eval only scores sessions that end after you turn it on, so set up your first evals as part of your first deploy, and you'll have results from the first call.

With the agent skills installed, ask your coding agent to "set up my first evals". It drafts evals from your agent's instructions and tools, and you approve them before they go live. Evals score session transcripts, so keep session recording on in your project. It's on by default for projects created in the dashboard.

Evals written before launch check what you told the agent to do. After a week or so of real sessions, ask your coding agent to review them against what callers actually did.

### After launch

Once your evals have results, your coding agent can explain failures ("why are my evals failing?") and fix them. When you're ready to automate that, the `improving-livekit-agents` skill runs the same work on a schedule and opens a pull request for each fix. Before you schedule it, protect your default branch and don't give the scheduled runs deploy credentials, so a person always approves and deploys each change.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
