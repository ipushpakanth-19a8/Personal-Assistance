"""Tests for Auto Conversation Mode covering all 10 required scenarios."""

from __future__ import annotations

import asyncio
from collections import deque

import numpy as np
import pytest

from edward.backend.app import create_app
from edward.brain.engine import EdwardBrain
from edward.config import Settings
from edward.event_bus import AssistantState
from edward.voice.audio_io import AudioIO
from edward.voice.conversation_manager import ConversationManager
from edward.voice.pipeline import VoicePipeline
from edward.voice.vad import VoiceActivityDetector
from edward.voice.wake_word import WakeWordDetector


class ScriptedAudioIO(AudioIO):
    """Simulates microphone frames without real hardware."""

    def __init__(self, chunks: list[np.ndarray] | None = None, raise_error: bool = False) -> None:
        super().__init__()
        self.chunks = deque(chunks or [])
        self.raise_error = raise_error

    def play_activation_chime(self, volume: float = 0.7) -> None:
        return

    def record_chunk(self, duration_sec: float = 0.08) -> np.ndarray:
        if self.raise_error:
            raise OSError("Simulated microphone disconnected")
        if self.chunks:
            return self.chunks.popleft()
        return np.zeros(int(self.sample_rate * duration_sec), dtype=np.float32)


class ScriptedSTT:
    def __init__(self, transcripts: list[str], fail: bool = False) -> None:
        self.transcripts = deque(transcripts)
        self.fail = fail

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        if self.fail:
            raise RuntimeError("Simulated STT/network failure")
        return self.transcripts.popleft() if self.transcripts else ""


class ScriptedTTS:
    def __init__(self, delay_sec: float = 0.02) -> None:
        self.spoken: list[str] = []
        self.is_speaking = False
        self.stopped = False
        self.delay_sec = delay_sec

    def stop(self) -> None:
        self.stopped = True
        self.is_speaking = False

    async def speak(self, text: str) -> None:
        self.stopped = False
        self.is_speaking = True
        self.spoken.append(text)
        try:
            elapsed = 0.0
            while elapsed < self.delay_sec and not self.stopped:
                await asyncio.sleep(0.01)
                elapsed += 0.01
        finally:
            self.is_speaking = False


@pytest.mark.asyncio
async def test_10_turn_auto_conversation_followups_and_topic_change(tmp_path):
    """Scenarios 1, 2, 3, 8: 10-turn conversation without repeating wake word, follow-ups, topic change, end & reactivate."""
    settings = Settings(edward_db_path=str(tmp_path / "conv10.db"), edward_llm_provider="local_fallback")
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()
    brain = EdwardBrain(settings=settings, db=rt.db, bus=rt.bus)

    turns = [
        "What is Python?",
        "What can I build using it?",
        "I want to learn Python.",
        "AI",
        "How long will it take?",
        "What time is it?",
        "Check my computer performance",
        "Tell me about Java instead.",
        "Explain machine learning.",
        "Goodbye Edward.",
    ]
    stt = ScriptedSTT(turns)
    tts = ScriptedTTS()
    pipeline = VoicePipeline(settings=settings, bus=rt.bus, brain=brain, audio_io=ScriptedAudioIO(), stt=stt, tts=tts)  # type: ignore[arg-type]

    await pipeline.conversation.start_session(greet=True)
    assert pipeline.conversation.in_session is True
    assert tts.spoken[0] == ConversationManager.GREETING_TEXT

    for i in range(10):
        res = await pipeline.conversation.process_turn(np.ones(1600, dtype=np.float32) * 0.1)
        assert res is not None

    assert pipeline.conversation.turn_count == 10
    assert pipeline.conversation.in_session is False
    assert rt.bus.current_state == AssistantState.STANDBY
    assert ConversationManager.GOODBYE_TEXT in tts.spoken[-1]

    # Reactivate session
    await pipeline.conversation.start_session(greet=True)
    assert pipeline.conversation.in_session is True
    await rt.db.close()


@pytest.mark.asyncio
async def test_barge_in_interruption_and_self_voice_guard(tmp_path):
    """Scenarios 4 & 10: Barge-in stops EDWARD immediately; normal room echo does not trigger self-voice."""
    settings = Settings(edward_db_path=str(tmp_path / "barge.db"), edward_llm_provider="local_fallback")
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()
    brain = EdwardBrain(settings=settings, db=rt.db, bus=rt.bus)

    # 1) Normal low-level echo chunks should NOT trigger barge-in
    echo_chunks = [np.ones(1280, dtype=np.float32) * 0.03 for _ in range(10)]
    vad = VoiceActivityDetector(sensitivity=0.5, onset_chunks=2, barge_in_multiplier=2.5)
    for c in echo_chunks:
        assert vad.detect_barge_in(c, required_hits=2) is False

    # 2) Loud deliberate user speech during TTS DOES trigger barge-in
    loud_chunks = [np.ones(1280, dtype=np.float32) * 0.35 for _ in range(6)]
    audio_io = ScriptedAudioIO(chunks=loud_chunks)
    tts = ScriptedTTS(delay_sec=0.5)
    cm = ConversationManager(
        settings=settings,
        bus=rt.bus,
        brain=brain,
        audio_io=audio_io,
        stt=ScriptedSTT(["Tell me about Java instead."]),  # type: ignore[arg-type]
        tts=tts,  # type: ignore[arg-type]
        vad=vad,
        wake_word=WakeWordDetector(),
    )

    interrupted = await cm.speak_with_barge_in("Python is a programming language used for many things...")
    assert interrupted is True
    assert tts.stopped is True

    # Self-voice guard: process_turn refuses to process while tts.is_speaking is True
    tts.is_speaking = True
    assert await cm.process_turn(np.ones(1600, dtype=np.float32) * 0.1) is None
    await rt.db.close()


@pytest.mark.asyncio
async def test_pause_tolerance_background_noise_mute_and_errors(tmp_path):
    """Scenarios 5, 6, 7, 9: Pause tolerance, noise rejection, mic mute, and error resilience."""
    settings = Settings(
        edward_db_path=str(tmp_path / "resilience.db"),
        edward_llm_provider="local_fallback",
        edward_silence_timeout_sec=0.8,
    )
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()
    brain = EdwardBrain(settings=settings, db=rt.db, bus=rt.bus)

    # Scenario 6: 1-chunk noise spike ignored when onset_chunks=2
    vad = VoiceActivityDetector(sensitivity=0.5, silence_timeout_chunks=6, onset_chunks=2)
    loud = np.ones(1280, dtype=np.float32) * 0.2
    quiet = np.zeros(1280, dtype=np.float32)
    vad.process_chunk(loud)
    assert vad._speech_started is False  # single spike ignored
    vad.process_chunk(quiet)

    # Scenario 5: Short thinking pause (3 quiet chunks < 6 timeout) does not cut off sentence
    vad.process_chunk(loud)
    vad.process_chunk(loud)
    assert vad._speech_started is True
    for _ in range(3):
        _, done = vad.process_chunk(quiet)
        assert done is False

    # Scenario 7: Mic mute prevents capture
    settings.edward_mic_muted = True
    cm = ConversationManager(
        settings=settings,
        bus=rt.bus,
        brain=brain,
        audio_io=ScriptedAudioIO([loud] * 5),
        stt=ScriptedSTT(["Hello"]),  # type: ignore[arg-type]
        tts=ScriptedTTS(),  # type: ignore[arg-type]
        vad=vad,
        wake_word=WakeWordDetector(),
    )
    muted_audio = await cm.capture_utterance(max_wait_chunks=10)
    assert muted_audio.size == 0

    # Scenario 9: Mic / STT failure transitions to ERROR state gracefully without crashing
    settings.edward_mic_muted = False
    failing_pipeline = VoicePipeline(
        settings=settings,
        bus=rt.bus,
        brain=brain,
        audio_io=ScriptedAudioIO(raise_error=True),
        stt=ScriptedSTT([], fail=True),  # type: ignore[arg-type]
        tts=ScriptedTTS(),  # type: ignore[arg-type]
    )
    failing_pipeline.wake_word.trigger_ptt()
    await failing_pipeline.start()
    await asyncio.sleep(0.35)
    await failing_pipeline.stop()
    assert rt.bus.current_state == AssistantState.ERROR

    await rt.db.close()
