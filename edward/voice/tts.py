"""Natural Text-to-Speech engine with Edge-TTS and pyttsx3 fallback + instant interruption."""

from __future__ import annotations

import asyncio
import io
import threading
import wave

import numpy as np

from edward.config import Settings
from edward.voice.audio_io import AudioIO


class TextToSpeech:
    """Speaks responses naturally with adjustable speed, volume, and barge-in stop."""

    def __init__(self, settings: Settings, audio_io: AudioIO) -> None:
        self.settings = settings
        self.audio_io = audio_io
        self._speaking = False
        self._stop_event = threading.Event()
        self._pyttsx_engine = None

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    def stop(self) -> None:
        """Interrupt speech immediately."""
        self._stop_event.set()
        self.audio_io.stop_playback()
        if self._pyttsx_engine is not None:
            try:
                self._pyttsx_engine.stop()
            except Exception:
                pass
        self._speaking = False

    async def speak(self, text: str) -> None:
        if not text.strip():
            return
        self._stop_event.clear()
        self._speaking = True
        try:
            if self.settings.edward_tts_engine == "edge":
                try:
                    await self._speak_edge(text)
                    return
                except Exception:
                    # Graceful offline fallback to Windows SAPI5 via pyttsx3
                    pass
            await asyncio.to_thread(self._speak_pyttsx3, text)
        finally:
            self._speaking = False

    async def _speak_edge(self, text: str) -> None:
        import edge_tts

        speed_pct = int(round((self.settings.edward_tts_speed - 1.0) * 100))
        rate_str = f"{speed_pct:+d}%"
        vol_pct = int(round((self.settings.edward_tts_volume - 1.0) * 100))
        vol_str = f"{vol_pct:+d}%"

        communicate = edge_tts.Communicate(
            text=text,
            voice=self.settings.edward_tts_voice,
            rate=rate_str,
            volume=vol_str,
        )
        audio_bytes = bytearray()
        async for chunk in communicate.stream():
            if self._stop_event.is_set():
                return
            if chunk["type"] == "audio":
                audio_bytes.extend(chunk["data"])

        if not audio_bytes or self._stop_event.is_set():
            return

        # Play MP3 via Windows MCI / temporary in-memory fallback or pyttsx3 if decoding unavailable
        await asyncio.to_thread(self._play_mp3_bytes, bytes(audio_bytes))

    def _play_mp3_bytes(self, mp3_data: bytes) -> None:
        import os
        import tempfile
        import winsound  # noqa: F401 - available on Windows

        # Use PySide6 QMediaPlayer or Windows MCI via ctypes winmm for zero-dependency MP3 playback
        import ctypes

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp.write(mp3_data)
            tmp_path = tmp.name

        alias = f"edward_tts_{threading.get_ident()}"
        winmm = ctypes.windll.winmm
        try:
            winmm.mciSendStringW(f'open "{tmp_path}" type mpegvideo alias {alias}', None, 0, None)
            vol = int(max(0, min(1000, self.settings.edward_tts_volume * 1000)))
            winmm.mciSendStringW(f"setaudio {alias} volume to {vol}", None, 0, None)
            winmm.mciSendStringW(f"play {alias}", None, 0, None)

            status_buf = ctypes.create_unicode_buffer(64)
            while not self._stop_event.is_set():
                winmm.mciSendStringW(f"status {alias} mode", status_buf, 64, None)
                if status_buf.value.lower() != "playing":
                    break
                self._stop_event.wait(0.05)
            winmm.mciSendStringW(f"stop {alias}", None, 0, None)
            winmm.mciSendStringW(f"close {alias}", None, 0, None)
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    def _speak_pyttsx3(self, text: str) -> None:
        import pyttsx3

        coinit = False
        try:
            import comtypes

            comtypes.CoInitialize()
            coinit = True
        except Exception:
            pass
        try:
            engine = pyttsx3.init()
            self._pyttsx_engine = engine
            base_rate = 175
            engine.setProperty("rate", int(base_rate * self.settings.edward_tts_speed))
            engine.setProperty("volume", max(0.0, min(1.0, self.settings.edward_tts_volume)))
            if not self._stop_event.is_set():
                engine.say(text)
                engine.runAndWait()
            self._pyttsx_engine = None
        finally:
            if coinit:
                try:
                    import comtypes

                    comtypes.CoUninitialize()
                except Exception:
                    pass
