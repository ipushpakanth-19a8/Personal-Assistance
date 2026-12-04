"""Unified entry point for EDWARD AI (Desktop Dashboard + Backend + Voice Pipeline)."""

from __future__ import annotations

import argparse
import sys
from typing import Any

import uvicorn

from edward.automation.watcher import WorkspaceWatcher
from edward.automation.windows_actions import WindowsAutomation
from edward.backend.app import create_app
from edward.brain.engine import EdwardBrain
from edward.config import Settings, get_settings
from edward.intelligence.scheduler import TaskReminderScheduler
from edward.intelligence.weather_news import IntelligenceService
from edward.voice.pipeline import VoicePipeline


async def build_runtime_services(settings: Settings | None = None) -> dict[str, Any]:
    """Initialize and wire all EDWARD AI subsystems."""
    cfg = settings or get_settings()
    app = create_app(cfg)
    rt = app.state.runtime
    await rt.db.init_db()

    intelligence = IntelligenceService()
    automation = WindowsAutomation(settings=cfg, db=rt.db, bus=rt.bus)
    scheduler = TaskReminderScheduler(db=rt.db, bus=rt.bus, intelligence=intelligence)
    brain = EdwardBrain(
        settings=cfg,
        db=rt.db,
        bus=rt.bus,
        automation=automation,
        scheduler=scheduler,
        intelligence=intelligence,
    )
    voice_pipeline = VoicePipeline(settings=cfg, bus=rt.bus, brain=brain)
    watcher = WorkspaceWatcher(folders=cfg.approved_folder_paths, bus=rt.bus)

    rt.automation = automation
    rt.scheduler = scheduler
    rt.brain = brain
    rt.voice_pipeline = voice_pipeline

    return {
        "app": app,
        "settings": cfg,
        "db": rt.db,
        "bus": rt.bus,
        "intelligence": intelligence,
        "automation": automation,
        "scheduler": scheduler,
        "brain": brain,
        "voice_pipeline": voice_pipeline,
        "watcher": watcher,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="EDWARD AI - Personal Voice Assistant")
    parser.add_argument("--headless", action="store_true", help="Run FastAPI backend without PySide6 GUI")
    args = parser.parse_args()

    settings = get_settings()

    if args.headless:
        import asyncio

        services = asyncio.run(build_runtime_services(settings))
        uvicorn.run(services["app"], host=settings.edward_host, port=settings.edward_port)
        return

    from PySide6.QtWidgets import QApplication
    from edward.ui.dashboard import EdwardDashboard

    qt_app = QApplication(sys.argv)
    window = EdwardDashboard(runtime_factory=lambda: build_runtime_services(settings))
    window.show()
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
