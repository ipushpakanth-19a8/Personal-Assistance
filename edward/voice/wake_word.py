"""Wake word detection ('Hey Edward') and Push-to-Talk trigger."""

from __future__ import annotations

import asyncio
import numpy as np


class WakeWordDetector:
    """Detects 'Hey Edward' via OpenWakeWord or lightweight keyword/PTT trigger."""

    def __init__(self, wake_phrase: str = "hey edward", threshold: float = 0.5) -> None:
        self.wake_phrase = wake_phrase.lower().strip()
        self.threshold = threshold
        self._oww_model = None
        self._ptt_event = asyncio.Event()

    def trigger_ptt(self) -> None:
        """Manually trigger listening via Push-to-Talk shortcut or UI button."""
        self._ptt_event.set()

    def consume_ptt(self) -> bool:
        if self._ptt_event.is_set():
            self._ptt_event.clear()
            return True
        return False

    def load_openwakeword(self) -> bool:
        """Attempt to load OpenWakeWord if installed."""
        if self._oww_model is not None:
            return True
        try:
            from openwakeword.model import Model

            self._oww_model = Model()
            return True
        except Exception:
            return False

    def detect_in_audio(self, pcm_int16: np.ndarray) -> bool:
        """Run OpenWakeWord inference on 16kHz int16 frame if loaded."""
        if self._oww_model is None:
            return False
        preds = self._oww_model.predict(pcm_int16)
        return any(score >= self.threshold for score in preds.values())

    def match_transcript(self, text: str) -> bool:
        """Check if a short transcript contains the wake phrase."""
        cleaned = text.lower().strip()
        return self.wake_phrase in cleaned or "edward" in cleaned.split()[:3]
