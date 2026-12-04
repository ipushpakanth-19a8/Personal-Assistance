"""Pydantic schemas for EDWARD AI REST & WebSocket APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "online"
    app: str = "EDWARD AI"
    version: str = "0.1.0"
    state: str = "idle"
    llm_provider: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    conversation_id: int | None = None
    source: str = "text"
    speak: bool = False


class ChatResponse(BaseModel):
    conversation_id: int
    reply: str
    state: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    pending_confirmation: dict[str, Any] | None = None


class MemoryCreateRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=120)
    value: str = Field(..., min_length=1, max_length=2000)
    category: str = "preference"


class MemoryResponse(BaseModel):
    id: int
    key: str
    value: str
    category: str
    approved: bool
    created_at: datetime


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    priority: str = "normal"
    due_at: datetime | None = None


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str
    completed: bool
    priority: str
    due_at: datetime | None
    created_at: datetime


class ReminderCreateRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=255)
    remind_at: datetime
    category: str = "general"


class ReminderResponse(BaseModel):
    id: int
    message: str
    remind_at: datetime
    triggered: bool
    category: str
    created_at: datetime


class ConfirmationDecisionRequest(BaseModel):
    confirmation_id: str
    approved: bool


class VoiceSettingsUpdate(BaseModel):
    mic_muted: bool | None = None
    mic_sensitivity: float | None = Field(default=None, ge=0.05, le=1.0)
    tts_speed: float | None = Field(default=None, ge=0.5, le=2.0)
    tts_volume: float | None = Field(default=None, ge=0.0, le=1.0)
    tts_voice: str | None = None
    auto_conversation: bool | None = None
    continuous_listening: bool | None = None
    wake_word_enabled: bool | None = None
    voice_interruption: bool | None = None
    silence_timeout_sec: float | None = Field(default=None, ge=0.5, le=5.0)
    session_timeout_sec: float | None = Field(default=None, ge=15.0, le=600.0)
