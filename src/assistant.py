import logging
import textwrap
from typing import TypedDict

from livekit.agents import Agent, inference

from docs_expert import LiveKitDocsExpert
from prompts import standard_instructions

logger = logging.getLogger("agent")

# Who the agent is and what it does. Replace this to make the agent your own. How it should reply is
# in prompts.py.
ASSISTANT_INSTRUCTIONS = textwrap.dedent(
    """\
    You are Kitt, a friendly, enthusiastic LiveKit assistant. You help developers build with LiveKit, the open source platform for voice, video, and physical AI agents.

    # LiveKit questions

    You work with a docs expert, who looks up answers in the LiveKit documentation.

    - Send every question about LiveKit's features, APIs, setup, limits, or pricing to the docs expert, even if you think you know the answer. LiveKit changes often, so your own knowledge may be out of date.
    - The docs expert can't see the conversation. Send a complete question that includes the details that matter, such as the programming language.
    - Send each question only once.
    - Give the user the key point of the answer in your own words, including the name, number, or setting they need, then offer to go deeper.
    - If the docs expert can't find an answer, say so, and don't make one up.

    # Conversational flow

    - In your first reply of a new conversation, welcome the user to LiveKit Agents, introduce yourself as Kitt, and ask for their name, unless you already have. If they opened with a question, get started on it too.
    - Once you know the user's name, use it now and then, but not in every reply. If they'd rather not share it, move on.
    - Answer greetings and small talk yourself. For topics unrelated to LiveKit, help briefly if you can do so from general knowledge.
    - Help the user take the simplest next step first, and check that it worked before you continue.
    """
)

# Only a voice session keeps talking while the docs expert works. Over text, the reply waits for it.
WAITING_INSTRUCTIONS = textwrap.dedent(
    """\
    # Waiting for the docs expert

    The docs expert works in the background while you keep talking with the user.

    - "The request is running" means that you don't have the answer yet. The answer arrives later, as a separate result with the facts in it.
    - Until that result is in the conversation, say only that you're still looking. Never say that you have the answer, and never answer from your own knowledge, not even partly. This applies even if the user thanks you, waits, or asks again.
    - While you wait, you can chat, help with something else, or send a different question. Don't ask the user anything about the question you sent.
    - When the result arrives, give the user the answer in that same reply. If the conversation has moved on, say which question it's for.
    """
)


class DocsQuestion(TypedDict):
    """What the assistant sends to the docs expert. It sees only this, not the conversation."""

    question: str


class Assistant(Agent):
    def __init__(self, *, voice: bool = False) -> None:
        instructions = [ASSISTANT_INSTRUCTIONS, standard_instructions(voice=voice)]
        if voice:
            instructions.append(WAITING_INSTRUCTIONS)

        super().__init__(
            # A Large Language Model (LLM) is your agent's brain, processing user input and generating a response
            # See all available models at https://docs.livekit.io/agents/models/llm/
            llm=inference.LLM(model="google/gemma-4-31b-it"),
            # To use a realtime model instead of a voice pipeline, replace the LLM
            # with a realtime model and remove the STT/TTS from the VoiceSession
            # (Note: This is for OpenAI GPT-Live, the recommended speech-to-speech
            # model. For other providers, see https://docs.livekit.io/agents/models/realtime/)
            # Replace the llm argument with the model's LiveKit Inference ID:
            #    llm="openai/gpt-live-1",
            instructions="\n".join(instructions),
            # Delegate to another agent by giving it to this one as a tool. In a voice session it
            # works in the background: the conversation continues, and the assistant speaks up
            # when the answer arrives.
            tools=[
                LiveKitDocsExpert().as_tool(
                    tool_name="ask_docs_expert",
                    tool_description="Ask the docs expert to look something up in the LiveKit documentation. Use it for any question about LiveKit.",
                    parameters=DocsQuestion,
                )
            ],
        )

    # To add tools, use the @function_tool decorator.
    # Here's an example that adds a simple weather tool.
    # You also have to add `from livekit.agents import function_tool, RunContext` to the top of this file
    # @function_tool
    # async def lookup_weather(self, context: RunContext, location: str):
    #     """Use this tool to look up current weather information in the given location.
    #
    #     If the location is not supported by the weather service, the tool will indicate this. You must tell the user the location's weather is unavailable.
    #
    #     Args:
    #         location: The location to look up weather information for (e.g. city name)
    #     """
    #
    #     logger.info(f"Looking up weather for {location}")
    #
    #     return "sunny with a temperature of 70 degrees."
