"""Speech-to-Text engine using Faster-Whisper."""

from __future__ import annotations

import numpy as np


class SpeechToText:
    """Converts 16kHz float32 audio arrays into text using faster-whisper."""

    def __init__(self, model_size: str = "base.en", device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed. Install it with `pip install faster-whisper`."
            ) from exc
        self._model = WhisperModel(self.model_size, device=self.device, compute_type=self.compute_type)
        return self._model

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        if audio.size == 0:
            return ""
        if float(np.sqrt(np.mean(np.square(audio.astype(np.float32))))) < 0.005:
            return ""
        model = self._ensure_model()
        segments, _ = model.transcribe(
            audio.astype(np.float32),
            language="en",
            beam_size=1,
            vad_filter=True,
            no_speech_threshold=0.6,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
