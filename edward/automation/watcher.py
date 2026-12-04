"""Workspace activity monitoring for approved folders using Watchdog."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from edward.event_bus import EventBus


class _ActivityHandler(FileSystemEventHandler):
    def __init__(self, loop: asyncio.AbstractEventLoop, bus: EventBus) -> None:
        self._loop = loop
        self._bus = bus

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        if self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._bus.emit(
                    "workspace_activity",
                    event_type=event.event_type,
                    path=str(event.src_path),
                ),
                self._loop,
            )


class WorkspaceWatcher:
    """Monitors user-approved workspace folders for file changes."""

    def __init__(self, folders: list[Path], bus: EventBus) -> None:
        self.folders = folders
        self.bus = bus
        self._observer: Any = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        if self._observer is not None or not self.folders:
            return
        observer = Observer()
        handler = _ActivityHandler(loop, self.bus)
        for folder in self.folders:
            if folder.exists() and folder.is_dir():
                observer.schedule(handler, str(folder), recursive=False)
        observer.start()
        self._observer = observer

    def stop(self) -> None:
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=2)
            self._observer = None
