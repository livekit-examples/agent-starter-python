from collections.abc import AsyncIterable

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    AgentServer,
    JobContext,
    ModelSettings,
    RunContext,
    TextSession,
    VoiceSession,
    cli,
    inference,
    room_io,
    tokenize,
)
from livekit.agents.a2a import A2ASessionContext
from livekit.agents.storage import AgentDBStorage
from livekit.plugins import ai_coustics

from assistant import Assistant

load_dotenv(".env.local")


# How the voice should say words it can get wrong, in Fish Audio's phoneme tags (Arpabet, one tag per
# spoken word). Other TTS providers use a different format. Only the voice sees these: the transcript
# and chat history keep the original text. Matches whole words, so list possessives separately.
# See https://docs.livekit.io/agents/models/tts/fishaudio/#customizing-pronunciation
PRONUNCIATIONS = {
    "LiveKit": "<|phoneme_start|>L AY V<|phoneme_end|> <|phoneme_start|>K IH T<|phoneme_end|>",
    "LiveKit's": "<|phoneme_start|>L AY V<|phoneme_end|> <|phoneme_start|>K IH T S<|phoneme_end|>",
}


# AgentDB stores conversation threads in your LiveKit Cloud project
server = AgentServer(agent_name="my-agent", storage=AgentDBStorage())


@server.rtc_session()
async def my_agent(ctx: JobContext):
    # Logging setup
    # Add any other context you want in all log entries here
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    # Set up a voice AI pipeline using AssemblyAI and Fish Audio
    session = VoiceSession(
        # Saves the conversation to the thread this session was dispatched with, and resumes it
        # when a later session uses the same thread. Without a thread, it's kept in memory only.
        context=ctx.store.bind(),
        # Speech-to-text (STT) is your agent's ears, turning the user's speech into text that the LLM can understand
        # See all available models at https://docs.livekit.io/agents/models/stt/
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        # Keyterms are words the STT should listen for, so it spells them correctly
        # See more at https://docs.livekit.io/agents/models/stt/keyterms/
        stt_context_options={
            # Words you know ahead of time, such as your company, product, and staff names.
            # These apply for the whole session. Replace these with your own.
            "keyterms": ["LiveKit", "Kitt"],
            # Picks up new words during the conversation, such as a caller's name. A background
            # LLM reads the transcript after each user turn, and adds a word only once the
            # conversation confirms its spelling. Set `enabled` to False to use only your list.
            "keyterm_detection": {"enabled": True},
        },
        # Text-to-speech (TTS) is your agent's voice, turning the LLM's text into speech that the user can hear
        # See all available models as well as voice selections at https://docs.livekit.io/agents/models/tts/
        tts=inference.TTS(
            model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"
        ),
        # Expressive mode injects the TTS provider's markup guide into the LLM prompt, so the model
        # emits inline delivery tags (emotion, pacing, non-verbal sounds) that the TTS renders and
        # the transcript never shows. Requires a TTS model that supports markup, such as the Fish
        # Audio model above.
        expressive=True,
    )

    # Apply the pronunciations to the text on its way to the TTS
    @session.tts_node
    def pronounce(
        run_ctx: RunContext, text: AsyncIterable[str], model_settings: ModelSettings
    ):
        text = tokenize.replace_words(text=text, replacements=PRONUNCIATIONS)
        return session.default.tts_node(run_ctx, text, model_settings)

    # A thread that already has history is being resumed. Check before the session starts, since
    # the session adds to the thread.
    is_resumed = ctx.thread is not None and bool(
        (await ctx.thread.chat_history()).items
    )

    # Start the session, which initializes the voice pipeline and warms up the models
    await session.start(
        agent=Assistant(voice=True),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=ai_coustics.audio_enhancement(
                    model=ai_coustics.EnhancerModel.QUAIL_VF_S
                ),
            ),
        ),
    )

    # # Add a virtual avatar to the session, if desired
    # # For other providers, see https://docs.livekit.io/agents/models/avatar/
    # avatar = anam.AvatarSession(
    #     persona_config=anam.PersonaConfig(
    #         name="...",
    #         avatarId="...",  # See https://docs.livekit.io/agents/models/avatar/plugins/anam
    #     ),
    # )
    # # Start the avatar and wait for it to join
    # await avatar.start(session, room=ctx.room)

    # Join the room and connect to the user
    await ctx.connect()

    # Speak first in a new conversation, and always on the phone, where callers expect an answer.
    # When a user resumes a thread in your app, wait for them to continue. Change this to suit
    # your app's UX.
    if not is_resumed:
        await session.generate_reply(
            instructions="Welcome the user to LiveKit Agents, introduce yourself as Kitt, their helpful LiveKit assistant, and ask for their name."
        )
    elif (
        await ctx.wait_for_participant()
    ).kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
        await session.generate_reply(
            instructions="Briefly welcome the caller back and offer to pick up where you left off."
        )


# The same agent over text, served as an A2A endpoint. It reads and writes the same threads as
# the voice session, so a conversation can move between the two.
@server.a2a_session(
    endpoint="chat",
    description="A friendly helper for developers building with LiveKit",
)
async def my_text_agent(ctx: A2ASessionContext):
    assistant = Assistant()
    session = TextSession(agent=assistant)
    async with session.run_stream(ctx.message, context=ctx.store.bind()) as stream:
        async for event in stream.stream_events():
            # The stream includes the docs expert's text too. Send only the assistant's.
            if event.type == "text_delta" and event.agent_name == assistant.name:
                yield event.delta


if __name__ == "__main__":
    cli.run_app(server)
