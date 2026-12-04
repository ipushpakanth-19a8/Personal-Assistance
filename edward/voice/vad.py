"""Voice Activity Detection (VAD) with noise-spike filtering and barge-in detection."""

from __future__ import annotations

import numpy as np

from edward.voice.audio_io import AudioIO


class VoiceActivityDetector:
    """Detects speech onset, end-of-speech silence, and barge-in during playback."""

    def __init__(
        self,
        sensitivity: float = 0.5,
        silence_timeout_chunks: int = 16,
        onset_chunks: int = 1,
        barge_in_multiplier: float = 2.2,
    ) -> None:
        self.sensitivity = max(0.05, min(1.0, sensitivity))
        self.silence_timeout_chunks = max(1, silence_timeout_chunks)
        self.onset_chunks = max(1, onset_chunks)
        self.barge_in_multiplier = barge_in_multiplier

        self._speech_started = False
        self._consecutive_speech = 0
        self._silent_chunks = 0
        self._barge_in_hits = 0
        self._noise_floor = 0.005

    @property
    def threshold(self) -> float:
        base = max(0.004, 0.032 * (1.05 - self.sensitivity))
        return max(base, self._noise_floor * 1.45)

    @property
    def barge_in_threshold(self) -> float:
        """Higher threshold during TTS playback to prevent self-voice echo triggers."""
        return self.threshold * self.barge_in_multiplier

    def reset(self) -> None:
        self._speech_started = False
        self._consecutive_speech = 0
        self._silent_chunks = 0
        self._barge_in_hits = 0

    def update_noise_floor(self, chunk: np.ndarray) -> None:
        """Slowly adapt ambient noise floor during silence."""
        rms = AudioIO.compute_rms(chunk)
        if rms < self.threshold:
            self._noise_floor = 0.9 * self._noise_floor + 0.1 * rms

    def is_speech(self, chunk: np.ndarray) -> bool:
        return AudioIO.compute_rms(chunk) >= self.threshold

    def detect_barge_in(self, chunk: np.ndarray, required_hits: int = 2) -> bool:
        """Detect deliberate user speech while EDWARD is speaking (ignores room echo)."""
        rms = AudioIO.compute_rms(chunk)
        if rms >= self.barge_in_threshold:
            self._barge_in_hits += 1
            if self._barge_in_hits >= required_hits:
                self._barge_in_hits = 0
                return True
        else:
            self._barge_in_hits = 0
        return False

    def process_chunk(self, chunk: np.ndarray) -> tuple[bool, bool]:
        """Process a chunk and return (is_speech_now, utterance_finished)."""
        speaking = self.is_speech(chunk)
        if speaking:
            self._consecutive_speech += 1
            self._silent_chunks = 0
            if self._consecutive_speech >= self.onset_chunks:
                self._speech_started = True
            return True, False

        self._consecutive_speech = 0
        if self._speech_started:
            self._silent_chunks += 1
            if self._silent_chunks >= self.silence_timeout_chunks:
                return False, True
        else:
            self.update_noise_floor(chunk)
        return False, False
