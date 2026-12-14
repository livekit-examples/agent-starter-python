import asyncio
import contextlib
import csv
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    AutoSubscribe,
    JobContext,
    JobProcess,
    StopResponse,
    STTContextOptions,
    TurnHandlingOptions,
    cli,
    inference,
    llm,
    room_io,
    stt,
    utils,
)
from livekit.plugins import ai_coustics, deepgram, silero

load_dotenv(".env.local")
logger = logging.getLogger("livekit-native-transcriber")

STT_LANGUAGE = os.getenv("STT_LANGUAGE", "id")
AIC_MODEL_NAME = os.getenv("AIC_MODEL", "QUAIL_VF_S")
SUPPRESS_BACKGROUND_SPEAKER = (
    os.getenv("SUPPRESS_BACKGROUND_SPEAKER", "true").lower() == "true"
)
ENABLE_KEYTERM_DETECTION = os.getenv("ENABLE_KEYTERM_DETECTION", "0") == "1"
BENCHMARK_DIR = Path("benchmarks")


def _parse_keyterms() -> list[str]:
    raw = os.getenv("STT_KEYTERMS", "LiveKit")
    return [term.strip() for term in raw.split(",") if term.strip()]


def _resolve_aic_model() -> ai_coustics.EnhancerModel:
    try:
        return ai_coustics.EnhancerModel[AIC_MODEL_NAME]
    except KeyError:
        logger.warning("AIC_MODEL=%s tidak dikenal, memakai QUAIL_VF_S", AIC_MODEL_NAME)
        return ai_coustics.EnhancerModel.QUAIL_VF_S


class TranscriptRecorder:
    """Thread/async-safe CSV recorder for LiveKit native session metrics & transcripts."""

    def __init__(self, room_name: str) -> None:
        BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
        safe_room = re.sub(r"[^A-Za-z0-9_.-]+", "_", room_name or "room")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.path = BENCHMARK_DIR / f"livekit_native_{safe_room}_{stamp}.csv"
        self._lock = asyncio.Lock()
        self._file: TextIO = self.path.open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        self._writer.writerow(
            [
                "iso_time",
                "room",
                "participant_identity",
                "event_type",
                "speaker_id",
                "started_speaking_at",
                "stopped_speaking_at",
                "transcription_delay_ms",
                "end_of_turn_delay_ms",
                "confidence",
                "text",
            ]
        )
        self._file.flush()
        self._room_name = room_name

    async def record(
        self,
        *,
        participant_identity: str,
        event_type: str,
        speaker_id: str = "",
        started_speaking_at: float | None = None,
        stopped_speaking_at: float | None = None,
        transcription_delay_ms: float | None = None,
        end_of_turn_delay_ms: float | None = None,
        confidence: float | None = None,
        text: str = "",
    ) -> None:
        iso_time = datetime.now(timezone.utc).isoformat()
        async with self._lock:
            self._writer.writerow(
                [
                    iso_time,
                    self._room_name,
                    participant_identity,
                    event_type,
                    speaker_id,
                    f"{started_speaking_at:.4f}"
                    if started_speaking_at is not None
                    else "",
                    f"{stopped_speaking_at:.4f}"
                    if stopped_speaking_at is not None
                    else "",
                    f"{transcription_delay_ms:.2f}"
                    if transcription_delay_ms is not None
                    else "",
                    f"{end_of_turn_delay_ms:.2f}"
                    if end_of_turn_delay_ms is not None
                    else "",
                    f"{confidence:.3f}" if confidence is not None else "",
                    text,
                ]
            )
            self._file.flush()

    def close(self) -> None:
        if not self._file.closed:
            self._file.close()


def _create_participant_stt() -> tuple[stt.STT, stt.STT]:
    """Create a per-participant diarized STT wrapped in MultiSpeakerAdapter."""
    if os.getenv("DEEPGRAM_API_KEY"):
        base_stt: stt.STT = deepgram.STT(
            model="nova-3",
            language=STT_LANGUAGE,
            enable_diarization=True,
        )
    else:
        base_stt = inference.STT(
            model="deepgram/nova-3",
            language=STT_LANGUAGE,
            extra_kwargs={"diarize": True},
        )

    adapter = stt.MultiSpeakerAdapter(
        stt=base_stt,
        detect_primary_speaker=True,
        suppress_background_speaker=SUPPRESS_BACKGROUND_SPEAKER,
        background_format="[bg:{speaker_id}] {text}",
    )
    return base_stt, adapter


class Transcriber(Agent):
    """Per-participant LiveKit Agent that transcribes turns without replying."""

    def __init__(
        self,
        *,
        participant_identity: str,
        stt_engine: stt.STT,
        room: rtc.Room,
        recorder: TranscriptRecorder,
        pending_tasks: set[asyncio.Task[None]],
    ) -> None:
        super().__init__(
            instructions="not-needed",
            stt=stt_engine,
        )
        self.participant_identity = participant_identity
        self._room = room
        self._recorder = recorder
        self._pending_tasks = pending_tasks

    def attach_session_listeners(self, session: AgentSession) -> None:
        @session.on("user_input_transcribed")
        def on_user_input_transcribed(event) -> None:
            if not event.is_final or not event.transcript.strip():
                return
            speaker = event.speaker_id or "-"
            logger.info(
                "[SEGMENT] [%s] [spk=%s] %s",
                self.participant_identity,
                speaker,
                event.transcript,
            )
            task = asyncio.create_task(
                self._recorder.record(
                    participant_identity=self.participant_identity,
                    event_type="segment_final",
                    speaker_id=speaker,
                    text=event.transcript,
                )
            )
            self._pending_tasks.add(task)
            task.add_done_callback(self._pending_tasks.discard)

    async def on_user_turn_completed(
        self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage
    ) -> None:
        text = (new_message.text_content or "").strip()
        if not text:
            raise StopResponse()

        m = new_message.metrics
        started_at = m.get("started_speaking_at")
        stopped_at = m.get("stopped_speaking_at")
        tx_delay = m.get("transcription_delay")
        eou_delay = m.get("end_of_turn_delay")
        tx_delay_ms = tx_delay * 1000.0 if tx_delay is not None else None
        eou_delay_ms = eou_delay * 1000.0 if eou_delay is not None else None

        delay_parts: list[str] = []
        if tx_delay_ms is not None:
            delay_parts.append(f"tx={tx_delay_ms:.0f}ms")
        if eou_delay_ms is not None:
            delay_parts.append(f"eou={eou_delay_ms:.0f}ms")
        delay_info = f" ({', '.join(delay_parts)})" if delay_parts else ""

        logger.info("[TURN] [%s]%s %s", self.participant_identity, delay_info, text)

        await self._recorder.record(
            participant_identity=self.participant_identity,
            event_type="turn_completed",
            started_speaking_at=started_at,
            stopped_speaking_at=stopped_at,
            transcription_delay_ms=tx_delay_ms,
            end_of_turn_delay_ms=eou_delay_ms,
            confidence=new_message.transcript_confidence,
            text=text,
        )

        with contextlib.suppress(Exception):
            await self._room.local_participant.send_text(
                f"[{self.participant_identity}]{delay_info} {text}",
                topic="lk.chat",
            )

        raise StopResponse()


class MultiUserTranscriber:
    """Official LiveKit pattern: one AgentSession per remote participant."""

    def __init__(
        self,
        *,
        ctx: JobContext,
        vad_model: silero.VAD,
        recorder: TranscriptRecorder,
    ) -> None:
        self.ctx = ctx
        self._vad = vad_model
        self._recorder = recorder
        self._aic_model = _resolve_aic_model()
        self._keyterms = _parse_keyterms()
        self._sessions: dict[str, tuple[AgentSession, stt.STT]] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._closing = False

    def start(self) -> None:
        self.ctx.room.on("participant_connected", self.on_participant_connected)
        self.ctx.room.on("participant_disconnected", self.on_participant_disconnected)

    async def aclose(self) -> None:
        self._closing = True
        self.ctx.room.off("participant_connected", self.on_participant_connected)
        self.ctx.room.off("participant_disconnected", self.on_participant_disconnected)

        if self._tasks:
            await utils.aio.cancel_and_wait(*self._tasks)

        entries = list(self._sessions.values())
        self._sessions.clear()
        await asyncio.gather(
            *[self._close_session(sess, base_stt) for sess, base_stt in entries],
            return_exceptions=True,
        )

    def on_participant_connected(self, participant: rtc.RemoteParticipant) -> None:
        if (
            self._closing
            or participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_AGENT
            or participant.identity in self._sessions
        ):
            return

        logger.info("[JOIN] Memulai session LiveKit untuk: %s", participant.identity)
        task = asyncio.create_task(self._start_session(participant))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def on_participant_disconnected(self, participant: rtc.RemoteParticipant) -> None:
        entry = self._sessions.pop(participant.identity, None)
        if entry is None:
            return
        sess, base_stt = entry
        logger.info("[LEAVE] Menutup session untuk: %s", participant.identity)
        task = asyncio.create_task(self._close_session(sess, base_stt))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _start_session(self, participant: rtc.RemoteParticipant) -> None:
        if participant.identity in self._sessions or self._closing:
            return

        base_stt, adapter_stt = _create_participant_stt()
        session = AgentSession(
            vad=self._vad,
            turn_handling=TurnHandlingOptions(
                turn_detection=inference.TurnDetector(),
            ),
            stt_context_options=STTContextOptions(
                keyterms=self._keyterms,
                keyterm_detection={"enabled": ENABLE_KEYTERM_DETECTION},
            ),
            user_away_timeout=None,
        )
        agent = Transcriber(
            participant_identity=participant.identity,
            stt_engine=adapter_stt,
            room=self.ctx.room,
            recorder=self._recorder,
            pending_tasks=self._tasks,
        )
        agent.attach_session_listeners(session)
        self._sessions[participant.identity] = (session, base_stt)

        try:
            await session.start(
                agent=agent,
                room=self.ctx.room,
                room_options=room_io.RoomOptions(
                    audio_input=room_io.AudioInputOptions(
                        noise_cancellation=ai_coustics.audio_enhancement(
                            model=self._aic_model
                        ),
                    ),
                    text_output=True,
                    audio_output=False,
                    text_input=False,
                    participant_identity=participant.identity,
                ),
            )
            logger.info(
                "[READY] Session aktif untuk %s (NC=%s, TurnDetector=on, MultiSpeaker=on)",
                participant.identity,
                self._aic_model.name,
            )
        except Exception:
            self._sessions.pop(participant.identity, None)
            await self._close_session(session, base_stt)
            logger.exception("Gagal memulai session untuk %s", participant.identity)

    async def _close_session(self, sess: AgentSession, base_stt: stt.STT) -> None:
        with contextlib.suppress(Exception):
            await sess.drain()
        with contextlib.suppress(Exception):
            await sess.aclose()
        with contextlib.suppress(Exception):
            await base_stt.aclose()


def prewarm(proc: JobProcess) -> None:
    import numpy.ma.core  # noqa: F401 - hindari blocking import saat frame pertama MultiSpeakerAdapter

    proc.userdata["vad"] = silero.VAD.load()


server = AgentServer(setup_fnc=prewarm, initialize_process_timeout=60.0)


@server.rtc_session()
async def entrypoint(ctx: JobContext) -> None:
    vad_model: silero.VAD = ctx.proc.userdata["vad"]
    recorder = TranscriptRecorder(ctx.room.name)
    logger.info("Data transkripsi & metrik LiveKit disimpan ke: %s", recorder.path)

    transcriber = MultiUserTranscriber(
        ctx=ctx,
        vad_model=vad_model,
        recorder=recorder,
    )
    transcriber.start()

    async def cleanup(_: str) -> None:
        await transcriber.aclose()
        recorder.close()

    ctx.add_shutdown_callback(cleanup)

    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    logger.info(
        "Agent terhubung ke room: %s | NC=%s | Lang=%s | Keyterms=%s",
        ctx.room.name,
        _resolve_aic_model().name,
        STT_LANGUAGE,
        _parse_keyterms(),
    )

    for participant in ctx.room.remote_participants.values():
        transcriber.on_participant_connected(participant)


if __name__ == "__main__":
    cli.run_app(server)
