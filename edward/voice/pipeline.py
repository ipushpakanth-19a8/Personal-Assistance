"""Full real-time voice conversation pipeline with Auto Conversation & Barge-In."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import numpy as np

from edward.config import Settings
from edward.event_bus import AssistantState, EventBus
from edward.voice.audio_io import AudioIO
from edward.voice.conversation_manager import ConversationManager
from edward.voice.stt import SpeechToText
from edward.voice.tts import TextToSpeech
from edward.voice.vad import VoiceActivityDetector
from edward.voice.wake_word import WakeWordDetector


class VoicePipeline:
    """Orchestrates wake word activation, continuous two-way conversation, and barge-in."""

    def __init__(
        self,
        settings: Settings,
        bus: EventBus,
        brain: Any,
        audio_io: AudioIO | None = None,
        stt: SpeechToText | None = None,
        tts: TextToSpeech | None = None,
        vad: VoiceActivityDetector | None = None,
        wake_word: WakeWordDetector | None = None,
    ) -> None:
        self.settings = settings
        self.bus = bus
        self.brain = brain
        self.audio_io = audio_io or AudioIO()
        self.stt = stt or SpeechToText(model_size=settings.edward_stt_model)
        self.tts = tts or TextToSpeech(settings=settings, audio_io=self.audio_io)
        self.vad = vad or VoiceActivityDetector(sensitivity=settings.edward_mic_sensitivity, onset_chunks=2)
        self.wake_word = wake_word or WakeWordDetector(wake_phrase=settings.edward_wake_word)
        self.conversation = ConversationManager(
            settings=settings,
            bus=bus,
            brain=brain,
            audio_io=self.audio_io,
            stt=self.stt,
            tts=self.tts,
            vad=self.vad,
            wake_word=self.wake_word,
        )
        self._running = False
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        self.tts.stop()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    def trigger_push_to_talk(self) -> None:
        """Interrupt any current speech and activate listening/session immediately."""
        if self.tts.is_speaking:
            self.tts.stop()
        self.wake_word.trigger_ptt()

    async def end_conversation(self) -> None:
        await self.conversation.end_session(speak_goodbye=True)

    async def speak_text(self, text: str) -> None:
        await self.conversation.speak_with_barge_in(text)
        if not self.conversation.in_session and not self.tts.is_speaking:
            await self.bus.emit("state_changed", state=AssistantState.IDLE.value)

    async def handle_utterance(self, audio: np.ndarray) -> dict[str, Any] | None:
        """Process a captured speech utterance: STT -> Brain -> TTS."""
        res = await self.conversation.process_turn(audio)
        if not self.conversation.in_session and not self.tts.is_speaking:
            await self.bus.emit("state_changed", state=AssistantState.IDLE.value)
        return res

    async def _loop(self) -> None:
        """Continuous wake-word + Auto Conversation loop."""
        oww_ready = self.wake_word.load_openwakeword()
        while self._running:
            try:
                if self.settings.edward_mic_muted:
                    await asyncio.sleep(0.15)
                    continue

                # If not in active conversation, wait for wake word or PTT
                if not self.conversation.in_session:
                    triggered = self.wake_word.consume_ptt()
                    if not triggered and self.settings.edward_wake_word_enabled:
                        chunk = await asyncio.to_thread(self.audio_io.record_chunk, 0.08)
                        await self.bus.emit("waveform", samples=self.audio_io.downsample_waveform(chunk))
                        if oww_ready:
                            pcm16 = (np.clip(chunk, -1.0, 1.0) * 32767).astype(np.int16)
                            if self.wake_word.detect_in_audio(pcm16):
                                triggered = True
                        elif self.vad.is_speech(chunk):
                            # Fallback wake-word: capture short phrase & match "Hey Edward"
                            wake_audio = await self.conversation.capture_utterance(
                                max_wait_chunks=35,
                                initial_chunks=[chunk],
                                emit_listening=False,
                                silence_timeout_override=8,
                            )
                            if wake_audio.size > 0:
                                text = await asyncio.to_thread(
                                    self.stt.transcribe, wake_audio, self.audio_io.sample_rate
                                )
                                if text and self.wake_word.match_transcript(text):
                                    triggered = True

                    if not triggered:
                        await asyncio.sleep(0.02)
                        continue

                    await self.conversation.start_session(greet=True)

                # Active Auto Conversation turn-taking loop
                while self._running and self.conversation.in_session:
                    if self.settings.edward_mic_muted:
                        await asyncio.sleep(0.15)
                        continue

                    audio = await self.conversation.capture_utterance()
                    if audio.size > 0:
                        await self.conversation.process_turn(audio)
                    elif (
                        time.monotonic() - self.conversation.last_activity_ts
                        > self.settings.edward_session_timeout_sec
                    ):
                        await self.conversation.end_session(speak_goodbye=False)
                        break

                    if not self.settings.edward_auto_conversation or not self.settings.edward_continuous_listening:
                        self.conversation.in_session = False
                        await self.bus.emit("state_changed", state=AssistantState.IDLE.value)
                        break
            except asyncio.CancelledError:
                break
            except Exception as exc:
                await self.bus.emit("state_changed", state=AssistantState.ERROR.value, error=str(exc))
                await asyncio.sleep(0.5)
