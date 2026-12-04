"""Configuration and environment settings for EDWARD AI."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # AI Provider
    edward_llm_provider: Literal["anthropic", "openai", "ollama", "local_fallback"] = "anthropic"
    edward_llm_model: str = "claude-3-5-sonnet-latest"
    anthropic_api_key: str = Field(default="", repr=False)
    openai_api_key: str = Field(default="", repr=False)
    openai_base_url: str = ""
    ollama_base_url: str = "http://localhost:11434"

    # Server
    edward_host: str = "127.0.0.1"
    edward_port: int = 8765

    # Database
    edward_db_path: str = "data/edward.db"

    # Voice & Auto Conversation
    edward_wake_word: str = "hey edward"
    edward_wake_word_enabled: bool = True
    edward_auto_conversation: bool = True
    edward_continuous_listening: bool = True
    edward_voice_interruption: bool = True
    edward_stt_model: str = "base.en"
    edward_tts_engine: Literal["edge", "pyttsx3", "piper"] = "edge"
    edward_tts_voice: str = "en-GB-RyanNeural"
    edward_tts_speed: float = 1.0
    edward_tts_volume: float = 0.9
    edward_mic_sensitivity: float = 0.5
    edward_silence_timeout_sec: float = 1.6
    edward_session_timeout_sec: float = 120.0
    edward_mic_muted: bool = False
    edward_save_recordings: bool = False

    # Security
    edward_approved_folders: str = "~/Documents,~/Desktop,~/Downloads"

    @property
    def db_full_path(self) -> Path:
        p = Path(self.edward_db_path)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.db_full_path.as_posix()}"

    @property
    def approved_folder_paths(self) -> list[Path]:
        paths: list[Path] = []
        for raw in self.edward_approved_folders.split(","):
            cleaned = raw.strip()
            if not cleaned:
                continue
            p = Path(cleaned).expanduser().resolve()
            if p.exists() and p.is_dir():
                paths.append(p)
        return paths


def get_settings() -> Settings:
    """Return a fresh Settings instance."""
    return Settings()
