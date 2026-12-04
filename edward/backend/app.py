"""FastAPI application for EDWARD AI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from edward import __app_name__, __version__
from edward.backend.schemas import (
    ChatRequest,
    ChatResponse,
    ConfirmationDecisionRequest,
    HealthResponse,
    MemoryCreateRequest,
    MemoryResponse,
    ReminderCreateRequest,
    ReminderResponse,
    TaskCreateRequest,
    TaskResponse,
    VoiceSettingsUpdate,
)
from edward.config import Settings, get_settings
from edward.database import DatabaseManager
from edward.event_bus import AssistantState, EventBus


class AppState:
    """Holds shared runtime services attached to FastAPI app."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.db = DatabaseManager(settings.database_url)
        self.bus = EventBus()
        self.brain: Any = None
        self.automation: Any = None
        self.scheduler: Any = None
        self.voice_pipeline: Any = None


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    runtime = AppState(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await runtime.db.init_db()
        await runtime.bus.emit("state_changed", state=AssistantState.IDLE.value)
        if runtime.scheduler is not None:
            await runtime.scheduler.start()
        yield
        if runtime.scheduler is not None:
            await runtime.scheduler.stop()
        await runtime.db.close()

    app = FastAPI(title=__app_name__, version=__version__, lifespan=lifespan)
    app.state.runtime = runtime

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1", "http://localhost"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            status="online",
            app=__app_name__,
            version=__version__,
            state=runtime.bus.current_state.value,
            llm_provider=runtime.settings.edward_llm_provider,
        )

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(req: ChatRequest) -> ChatResponse:
        if runtime.brain is None:
            # Phase 1 fallback before brain is attached
            return ChatResponse(
                conversation_id=req.conversation_id or 1,
                reply="Systems are initializing. AI brain is not yet attached.",
                state=runtime.bus.current_state.value,
            )
        result = await runtime.brain.process_message(
            user_text=req.message,
            conversation_id=req.conversation_id,
            source=req.source,
        )
        if req.speak and runtime.voice_pipeline is not None and result.get("reply"):
            await runtime.voice_pipeline.speak_text(result["reply"])
        return ChatResponse(
            conversation_id=result["conversation_id"],
            reply=result["reply"],
            state=runtime.bus.current_state.value,
            tool_calls=result.get("tool_calls", []),
            pending_confirmation=result.get("pending_confirmation"),
        )

    @app.post("/api/confirm")
    async def confirm_action(req: ConfirmationDecisionRequest) -> dict[str, Any]:
        if runtime.automation is None:
            raise HTTPException(status_code=503, detail="Automation module not initialized")
        return await runtime.automation.resolve_confirmation(req.confirmation_id, req.approved)

    @app.get("/api/system/status")
    async def system_status() -> dict[str, Any]:
        if runtime.automation is None:
            return {"status": "unavailable"}
        return runtime.automation.get_system_status()

    @app.get("/api/memories", response_model=list[MemoryResponse])
    async def list_memories() -> list[Any]:
        if runtime.brain is None:
            return []
        return await runtime.brain.memory.list_memories()

    @app.post("/api/memories", response_model=MemoryResponse)
    async def add_memory(req: MemoryCreateRequest) -> Any:
        if runtime.brain is None:
            raise HTTPException(status_code=503, detail="Brain not initialized")
        return await runtime.brain.memory.save_memory(req.key, req.value, req.category, approved=True)

    @app.get("/api/tasks", response_model=list[TaskResponse])
    async def list_tasks() -> list[Any]:
        if runtime.scheduler is None:
            return []
        return await runtime.scheduler.list_tasks()

    @app.post("/api/tasks", response_model=TaskResponse)
    async def create_task(req: TaskCreateRequest) -> Any:
        if runtime.scheduler is None:
            raise HTTPException(status_code=503, detail="Scheduler not initialized")
        return await runtime.scheduler.create_task(
            title=req.title, description=req.description, priority=req.priority, due_at=req.due_at
        )

    @app.post("/api/tasks/{task_id}/complete")
    async def complete_task(task_id: int) -> dict[str, Any]:
        if runtime.scheduler is None:
            raise HTTPException(status_code=503, detail="Scheduler not initialized")
        ok = await runtime.scheduler.complete_task(task_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Task not found")
        return {"id": task_id, "completed": True}

    @app.get("/api/reminders", response_model=list[ReminderResponse])
    async def list_reminders() -> list[Any]:
        if runtime.scheduler is None:
            return []
        return await runtime.scheduler.list_reminders()

    @app.post("/api/reminders", response_model=ReminderResponse)
    async def create_reminder(req: ReminderCreateRequest) -> Any:
        if runtime.scheduler is None:
            raise HTTPException(status_code=503, detail="Scheduler not initialized")
        return await runtime.scheduler.create_reminder(
            message=req.message, remind_at=req.remind_at, category=req.category
        )

    @app.post("/api/voice/settings")
    async def update_voice_settings(req: VoiceSettingsUpdate) -> dict[str, Any]:
        mapping = {
            "mic_muted": "edward_mic_muted",
            "mic_sensitivity": "edward_mic_sensitivity",
            "tts_speed": "edward_tts_speed",
            "tts_volume": "edward_tts_volume",
            "tts_voice": "edward_tts_voice",
            "auto_conversation": "edward_auto_conversation",
            "continuous_listening": "edward_continuous_listening",
            "wake_word_enabled": "edward_wake_word_enabled",
            "voice_interruption": "edward_voice_interruption",
            "silence_timeout_sec": "edward_silence_timeout_sec",
            "session_timeout_sec": "edward_session_timeout_sec",
        }
        for field_name, attr_name in mapping.items():
            val = getattr(req, field_name)
            if val is not None:
                setattr(runtime.settings, attr_name, val)

        snapshot = {
            "mic_muted": runtime.settings.edward_mic_muted,
            "mic_sensitivity": runtime.settings.edward_mic_sensitivity,
            "tts_speed": runtime.settings.edward_tts_speed,
            "tts_volume": runtime.settings.edward_tts_volume,
            "tts_voice": runtime.settings.edward_tts_voice,
            "auto_conversation": runtime.settings.edward_auto_conversation,
            "continuous_listening": runtime.settings.edward_continuous_listening,
            "wake_word_enabled": runtime.settings.edward_wake_word_enabled,
            "voice_interruption": runtime.settings.edward_voice_interruption,
            "silence_timeout_sec": runtime.settings.edward_silence_timeout_sec,
            "session_timeout_sec": runtime.settings.edward_session_timeout_sec,
        }
        await runtime.bus.emit("voice_settings_updated", **snapshot)
        return snapshot

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket) -> None:
        await runtime.bus.connect_ws(ws)
        try:
            while True:
                data = await ws.receive_json()
                if data.get("type") == "ping":
                    await ws.send_json({"type": "pong"})
        except WebSocketDisconnect:
            await runtime.bus.disconnect_ws(ws)
        except Exception:
            await runtime.bus.disconnect_ws(ws)

    return app
