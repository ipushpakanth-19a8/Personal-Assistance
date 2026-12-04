"""Dedicated Conversation Manager for continuous two-way voice dialogue."""

from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Any

import numpy as np

from edward.config import Settings
from edward.event_bus import AssistantState, EventBus
from edward.voice.audio_io import AudioIO
from edward.voice.stt import SpeechToText
from edward.voice.tts import TextToSpeech
from edward.voice.vad import VoiceActivityDetector
from edward.voice.wake_word import WakeWordDetector


END_CONVERSATION_PHRASES = (
    "goodbye edward",
    "bye edward",
    "stop conversation",
    "end conversation",
    "go to standby",
    "standby mode",
    "that's all for now",
    "thats all for now",
    "you can rest now",
    "nevermind edward",
)


class ConversationManager:
    """Manages active two-way voice sessions, turn-taking, barge-in, and standby."""

    GREETING_TEXT = "Hey there! Good to hear you. What are we working on today?"
    GOODBYE_TEXT = "Anytime! Take care, and just say Hey Edward whenever you want to pick back up."

    def __init__(
        self,
        settings: Settings,
        bus: EventBus,
        brain: Any,
        audio_io: AudioIO,
        stt: SpeechToText,
        tts: TextToSpeech,
        vad: VoiceActivityDetector,
        wake_word: WakeWordDetector,
    ) -> None:
        self.settings = settings
        self.bus = bus
        self.brain = brain
        self.audio_io = audio_io
        self.stt = stt
        self.tts = tts
        self.vad = vad
        self.wake_word = wake_word

        self.in_session: bool = False
        self.conversation_id: int | None = None
        self.turn_count: int = 0
        self.last_activity_ts: float = time.monotonic()
        self._interrupted: bool = False
        self._chunk_duration: float = 0.08

    @staticmethod
    def is_end_command(transcript: str) -> bool:
        cleaned = transcript.lower().strip().rstrip(".!?")
        return any(phrase in cleaned for phrase in END_CONVERSATION_PHRASES)

    async def start_session(self, greet: bool = True) -> None:
        """Activate a continuous conversation session after wake word or PTT."""
        self.in_session = True
        self.turn_count = 0
        self.last_activity_ts = time.monotonic()
        await self.bus.emit("state_changed", state=AssistantState.WAKE_WORD_DETECTED.value)
        await self.bus.emit("wake_word_detected", wake_word=self.settings.edward_wake_word)
        await asyncio.to_thread(self.audio_io.play_activation_chime, self.settings.edward_tts_volume)
        if greet:
            await self.speak_with_barge_in(self.GREETING_TEXT)

    async def end_session(self, speak_goodbye: bool = True) -> None:
        """Gracefully exit conversation mode and return to standby/idle."""
        self.in_session = False
        if speak_goodbye:
            await self.bus.emit("state_changed", state=AssistantState.SPEAKING.value)
            await self.tts.speak(self.GOODBYE_TEXT)
        await self.bus.emit("state_changed", state=AssistantState.STANDBY.value)

    async def speak_with_barge_in(self, text: str) -> bool:
        """Speak text while monitoring mic for user interruption. Returns True if interrupted."""
        if not text.strip():
            return False

        self._interrupted = False
        await self.bus.emit("state_changed", state=AssistantState.SPEAKING.value)

        speak_task = asyncio.create_task(self.tts.speak(text))
        monitor_task = asyncio.create_task(self._monitor_barge_in(speak_task))

        try:
            await speak_task
        finally:
            if not monitor_task.done():
                monitor_task.cancel()
                try:
                    await monitor_task
                except asyncio.CancelledError:
                    pass

        if self._interrupted:
            await self.bus.emit("state_changed", state=AssistantState.INTERRUPTED.value)
            await self.bus.emit("interrupted", reason="user_barge_in")
            return True

        # Brief echo guard so trailing speaker audio is not captured as user speech
        await asyncio.sleep(0.2)
        return False

    async def _monitor_barge_in(self, speak_task: asyncio.Task[None]) -> None:
        """Watch microphone during TTS playback for deliberate user interruption."""
        self.vad.reset()
        while not speak_task.done():
            if self.settings.edward_mic_muted or not self.settings.edward_voice_interruption:
                await asyncio.sleep(0.08)
                continue
            try:
                chunk = await asyncio.to_thread(self.audio_io.record_chunk, self._chunk_duration)
                await self.bus.emit("waveform", samples=self.audio_io.downsample_waveform(chunk))
                if self.vad.detect_barge_in(chunk, required_hits=2):
                    self._interrupted = True
                    self.tts.stop()
                    return
            except asyncio.CancelledError:
                return
            except Exception:
                await asyncio.sleep(0.1)

    async def capture_utterance(
        self,
        max_wait_chunks: int = 200,
        initial_chunks: list[np.ndarray] | None = None,
        emit_listening: bool = True,
        silence_timeout_override: int | None = None,
    ) -> np.ndarray:
        """Listen continuously until user speaks and finishes their sentence."""
        self.vad.sensitivity = self.settings.edward_mic_sensitivity
        self.vad.silence_timeout_chunks = silence_timeout_override or max(
            4, int(self.settings.edward_silence_timeout_sec / self._chunk_duration)
        )
        self.vad.reset()

        pre_roll: deque[np.ndarray] = deque(maxlen=4)
        frames: list[np.ndarray] = []
        speech_detected = False

        if initial_chunks:
            speech_detected = True
            self.vad._speech_started = True
            frames.extend(initial_chunks)

        if emit_listening:
            await self.bus.emit("state_changed", state=AssistantState.LISTENING.value)

        for _ in range(max_wait_chunks):
            if self.settings.edward_mic_muted:
                break
            chunk = await asyncio.to_thread(self.audio_io.record_chunk, self._chunk_duration)
            await self.bus.emit("waveform", samples=self.audio_io.downsample_waveform(chunk))

            speaking, finished = self.vad.process_chunk(chunk)
            if not speech_detected:
                pre_roll.append(chunk)
                if self.vad._speech_started:
                    speech_detected = True
                    frames.extend(pre_roll)
            else:
                frames.append(chunk)
                if finished:
                    break

            # Check session timeout while waiting for user to start speaking
            if not speech_detected and (time.monotonic() - self.last_activity_ts) > self.settings.edward_session_timeout_sec:
                return np.array([], dtype=np.float32)

        if not speech_detected:
            return np.array([], dtype=np.float32)
        return np.concatenate(frames) if frames else np.array([], dtype=np.float32)

    async def process_turn(self, audio: np.ndarray) -> dict[str, Any] | None:
        """Process a captured utterance: STT -> End check -> Brain -> Speak with barge-in."""
        if audio.size == 0:
            return None

        # Never process audio if TTS is somehow still active (self-voice guard)
        if self.tts.is_speaking:
            return None

        await self.bus.emit("state_changed", state=AssistantState.PROCESSING.value)
        transcript = await asyncio.to_thread(self.stt.transcribe, audio, self.audio_io.sample_rate)
        if not transcript or not transcript.strip():
            return None

        self.last_activity_ts = time.monotonic()
        self.turn_count += 1
        await self.bus.emit("transcript", text=transcript)

        if self.is_end_command(transcript):
            await self.end_session(speak_goodbye=True)
            return {"ended": True, "transcript": transcript, "reply": self.GOODBYE_TEXT}

        result = await self.brain.process_message(
            user_text=transcript,
            conversation_id=self.conversation_id,
            source="voice",
        )
        self.conversation_id = result["conversation_id"]
        reply = result.get("reply", "")
        if reply:
            interrupted = await self.speak_with_barge_in(reply)
            result["interrupted"] = interrupted
        return result
