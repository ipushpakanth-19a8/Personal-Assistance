"""Audio input/output, waveform metering, and activation chime synthesis."""

from __future__ import annotations

import queue
import threading
from typing import Callable

import numpy as np

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - headless environments without audio drivers
    sd = None  # type: ignore[assignment]


class AudioIO:
    """Manages microphone capture, speaker playback, and barge-in interruption."""

    def __init__(self, sample_rate: int = 16000, channels: int = 1) -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self._playback_lock = threading.Lock()
        self._is_playing = False
        self._stop_requested = threading.Event()
        self._in_stream = None
        self._in_queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=64)
        self._stream_lock = threading.Lock()

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    @staticmethod
    def compute_rms(audio_chunk: np.ndarray) -> float:
        if audio_chunk.size == 0:
            return 0.0
        arr = audio_chunk.astype(np.float32)
        return float(np.sqrt(np.mean(np.square(arr))))

    @staticmethod
    def downsample_waveform(audio_chunk: np.ndarray, bins: int = 32) -> list[float]:
        if audio_chunk.size == 0:
            return [0.0] * bins
        flat = np.abs(audio_chunk.astype(np.float32).flatten())
        step = max(1, len(flat) // bins)
        samples = [float(np.mean(flat[i : i + step])) for i in range(0, min(len(flat), bins * step), step)]
        while len(samples) < bins:
            samples.append(0.0)
        return [min(1.0, s * 4.0) for s in samples[:bins]]

    def synthesize_chime(self) -> np.ndarray:
        """Generate a subtle futuristic two-tone activation chime."""
        sr = self.sample_rate
        t1 = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
        t2 = np.linspace(0, 0.14, int(sr * 0.14), endpoint=False)
        tone1 = 0.25 * np.sin(2 * np.pi * 660 * t1) * np.hanning(len(t1))
        tone2 = 0.28 * np.sin(2 * np.pi * 990 * t2) * np.hanning(len(t2))
        gap = np.zeros(int(sr * 0.02), dtype=np.float32)
        return np.concatenate([tone1, gap, tone2]).astype(np.float32)

    def play_audio(self, samples: np.ndarray, sample_rate: int | None = None, volume: float = 0.9) -> None:
        """Play float32 audio samples synchronously with stop/interrupt support."""
        if sd is None or samples.size == 0:
            return
        sr = sample_rate or self.sample_rate
        scaled = np.clip(samples.astype(np.float32) * float(volume), -1.0, 1.0)
        self._stop_requested.clear()
        with self._playback_lock:
            self._is_playing = True
            try:
                sd.play(scaled, samplerate=sr, blocking=False)
                total_ms = int((len(scaled) / sr) * 1000)
                elapsed = 0
                while elapsed < total_ms:
                    if self._stop_requested.wait(timeout=0.05):
                        sd.stop()
                        break
                    elapsed += 50
                sd.wait()
            finally:
                self._is_playing = False

    def play_activation_chime(self, volume: float = 0.7) -> None:
        self.play_audio(self.synthesize_chime(), sample_rate=self.sample_rate, volume=volume)

    def stop_playback(self) -> None:
        """Immediately halt current audio playback (used for barge-in)."""
        self._stop_requested.set()
        if sd is not None:
            try:
                sd.stop()
            except Exception:
                pass
        self._is_playing = False

    def _ensure_input_stream(self, blocksize: int) -> None:
        if sd is None:
            return
        with self._stream_lock:
            if self._in_stream is not None and self._in_stream.active:
                return

            def _cb(indata, frames, time_info, status):  # noqa: ANN001
                chunk = indata[:, 0].copy()
                if self._in_queue.full():
                    try:
                        self._in_queue.get_nowait()
                    except queue.Empty:
                        pass
                try:
                    self._in_queue.put_nowait(chunk)
                except queue.Full:
                    pass

            self._in_stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                blocksize=blocksize,
                callback=_cb,
            )
            self._in_stream.start()

    def close_input_stream(self) -> None:
        with self._stream_lock:
            if self._in_stream is not None:
                try:
                    self._in_stream.stop()
                    self._in_stream.close()
                except Exception:
                    pass
                self._in_stream = None

    def record_chunk(self, duration_sec: float = 0.08) -> np.ndarray:
        """Capture a short microphone frame from a persistent InputStream without saving to disk."""
        frames = int(self.sample_rate * duration_sec)
        if sd is None:
            return np.zeros(frames, dtype=np.float32)
        self._ensure_input_stream(frames)
        try:
            return self._in_queue.get(timeout=max(0.5, duration_sec * 4))
        except queue.Empty:
            return np.zeros(frames, dtype=np.float32)

    def stream_input(self, callback: Callable[[np.ndarray], None], blocksize: int = 1280):
        """Return an open sounddevice InputStream context manager."""
        if sd is None:
            raise RuntimeError("sounddevice is not available in this environment.")

        def _cb(indata, frames, time_info, status):  # noqa: ANN001
            callback(indata[:, 0].copy())

        return sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="float32",
            blocksize=blocksize,
            callback=_cb,
        )
