"""Phase 3 tests: AudioIO, VAD, TTS, and VoicePipeline utterance handling."""

from __future__ import annotations

import numpy as np
import pytest

from edward.backend.app import create_app
from edward.brain.engine import EdwardBrain
from edward.config import Settings
from edward.voice.audio_io import AudioIO
from edward.voice.pipeline import VoicePipeline
from edward.voice.vad import VoiceActivityDetector


class DummySTT:
    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        return "Hey Edward, what time is it?"


class DummyTTS:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.is_speaking = False

    def stop(self) -> None:
        self.is_speaking = False

    async def speak(self, text: str) -> None:
        self.is_speaking = True
        self.spoken.append(text)
        self.is_speaking = False


def test_audio_io_chime_and_waveform():
    io = AudioIO()
    chime = io.synthesize_chime()
    assert chime.size > 0
    wf = io.downsample_waveform(chime, bins=16)
    assert len(wf) == 16
    assert all(0.0 <= v <= 1.0 for v in wf)


def test_vad_speech_and_silence():
    vad = VoiceActivityDetector(sensitivity=0.6, silence_timeout_chunks=3)
    loud = np.ones(1280, dtype=np.float32) * 0.2
    quiet = np.zeros(1280, dtype=np.float32)

    speaking, done = vad.process_chunk(loud)
    assert speaking is True and done is False

    for _ in range(2):
        _, done = vad.process_chunk(quiet)
        assert done is False
    _, done = vad.process_chunk(quiet)
    assert done is True


@pytest.mark.asyncio
async def test_voice_pipeline_utterance(tmp_path):
    settings = Settings(edward_db_path=str(tmp_path / "voice.db"), edward_llm_provider="local_fallback")
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()
    brain = EdwardBrain(settings=settings, db=rt.db, bus=rt.bus)

    tts = DummyTTS()
    pipeline = VoicePipeline(settings=settings, bus=rt.bus, brain=brain, stt=DummySTT(), tts=tts)  # type: ignore[arg-type]

    res = await pipeline.handle_utterance(np.ones(1600, dtype=np.float32) * 0.1)
    assert res is not None
    assert len(tts.spoken) == 1
    assert "currently" in tts.spoken[0].lower() or "online" in tts.spoken[0].lower()
    await rt.db.close()
