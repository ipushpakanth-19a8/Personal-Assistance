"""Real-time event bus and WebSocket connection manager."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine

from fastapi import WebSocket


class AssistantState(str, Enum):
    IDLE = "idle"
    WAKE_WORD_DETECTED = "wake_word_detected"
    LISTENING = "listening"
    PROCESSING = "processing"
    THINKING = "thinking"
    SPEAKING = "speaking"
    INTERRUPTED = "interrupted"
    STANDBY = "standby"
    ERROR = "error"


class EventBus:
    """In-process async pub-sub bus + WebSocket broadcaster."""

    def __init__(self) -> None:
        self._subscribers: list[Callable[[dict[str, Any]], Coroutine[Any, Any, None]]] = []
        self._websockets: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self.current_state: AssistantState = AssistantState.IDLE

    def subscribe(self, callback: Callable[[dict[str, Any]], Coroutine[Any, Any, None]]) -> None:
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[dict[str, Any]], Coroutine[Any, Any, None]]) -> None:
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    async def connect_ws(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._websockets.add(ws)
        await ws.send_json(
            {
                "type": "state_changed",
                "state": self.current_state.value,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    async def disconnect_ws(self, ws: WebSocket) -> None:
        async with self._lock:
            self._websockets.discard(ws)

    async def emit(self, event_type: str, **payload: Any) -> None:
        """Broadcast an event to all subscribers and connected WebSocket clients."""
        if event_type == "state_changed" and "state" in payload:
            try:
                self.current_state = AssistantState(payload["state"])
            except ValueError:
                pass

        event = {
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **payload,
        }

        for cb in list(self._subscribers):
            try:
                await cb(event)
            except Exception:
                pass

        async with self._lock:
            dead: list[WebSocket] = []
            for ws in self._websockets:
                try:
                    await ws.send_json(event)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self._websockets.discard(ws)
