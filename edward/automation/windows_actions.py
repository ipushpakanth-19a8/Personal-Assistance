"""Safe Windows computer operations with allowlisting, confirmation, and audit logging."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
import webbrowser
from pathlib import Path
from typing import Any, Awaitable, Callable

from edward.automation.allowlist import (
    resolve_allowed_app,
    resolve_approved_folder,
    validate_safe_url,
)
from edward.automation.system_info import collect_system_status
from edward.config import Settings
from edward.database import AuditLog, DatabaseManager
from edward.event_bus import EventBus


class WindowsAutomation:
    """Executes allowlisted Windows actions and maintains a security audit log."""

    def __init__(self, settings: Settings, db: DatabaseManager, bus: EventBus) -> None:
        self.settings = settings
        self.db = db
        self.bus = bus
        self._pending_confirmations: dict[str, dict[str, Any]] = {}

    async def _log_audit(self, action: str, target: str, status: str, details: str = "") -> None:
        async with self.db.session_factory() as session:
            entry = AuditLog(action=action, target=target, status=status, details=details)
            session.add(entry)
            await session.commit()

    def get_system_status(self) -> dict[str, Any]:
        return collect_system_status()

    async def open_application(self, app_name: str, dry_run: bool = False) -> dict[str, Any]:
        resolved = resolve_allowed_app(app_name)
        if resolved is None:
            await self._log_audit("open_application", app_name, "denied", "Not in fixed allowlist")
            return {"ok": False, "error": f"'{app_name}' is not in the approved application allowlist."}

        canonical, candidates = resolved
        if dry_run:
            await self._log_audit("open_application", canonical, "allowed", "dry_run")
            return {"ok": True, "app": canonical, "dry_run": True}

        for exe in candidates:
            path = shutil.which(exe)
            if path:
                subprocess.Popen([path], shell=False)
                await self._log_audit("open_application", canonical, "executed", path)
                return {"ok": True, "app": canonical, "executable": path}

        # Try Windows Start / App Paths via os.startfile for registered apps like Chrome/Code
        try:
            os.startfile(candidates[0])  # type: ignore[attr-defined]
            await self._log_audit("open_application", canonical, "executed", candidates[0])
            return {"ok": True, "app": canonical, "executable": candidates[0]}
        except Exception as exc:
            await self._log_audit("open_application", canonical, "failed", str(exc))
            return {"ok": False, "error": f"Could not launch {canonical}: {exc}"}

    async def open_website(self, url: str, dry_run: bool = False) -> dict[str, Any]:
        safe_url = validate_safe_url(url)
        if safe_url is None:
            await self._log_audit("open_website", url, "denied", "Invalid or unsafe URL scheme")
            return {"ok": False, "error": f"URL '{url}' is not a valid safe HTTP/HTTPS address."}

        if not dry_run:
            webbrowser.open(safe_url)
        await self._log_audit("open_website", safe_url, "executed" if not dry_run else "allowed")
        return {"ok": True, "url": safe_url}

    async def open_folder(self, folder_name: str, dry_run: bool = False) -> dict[str, Any]:
        folder = resolve_approved_folder(folder_name, self.settings.approved_folder_paths)
        if folder is None:
            await self._log_audit("open_folder", folder_name, "denied", "Outside approved folders")
            return {"ok": False, "error": f"Folder '{folder_name}' is not in your user-approved folders."}

        if not dry_run:
            subprocess.Popen(["explorer.exe", str(folder)], shell=False)
        await self._log_audit("open_folder", str(folder), "executed" if not dry_run else "allowed")
        return {"ok": True, "path": str(folder)}

    async def search_files(self, query: str, limit: int = 20) -> dict[str, Any]:
        q = query.strip().lower()
        if not q:
            return {"ok": False, "error": "Empty search query."}

        matches: list[str] = []
        for root in self.settings.approved_folder_paths:
            for dirpath, _, filenames in os.walk(root):
                for fname in filenames:
                    if q in fname.lower():
                        matches.append(str(Path(dirpath) / fname))
                        if len(matches) >= limit:
                            await self._log_audit("search_files", q, "executed", f"Found {len(matches)} matches")
                            return {"ok": True, "query": query, "matches": matches}
        await self._log_audit("search_files", q, "executed", f"Found {len(matches)} matches")
        return {"ok": True, "query": query, "matches": matches}

    async def set_system_volume(self, level: int | None = None, mute: bool | None = None) -> dict[str, Any]:
        try:
            from ctypes import POINTER, cast
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            if level is not None:
                clamped = max(0, min(100, int(level)))
                volume.SetMasterVolumeLevelScalar(clamped / 100.0, None)
            if mute is not None:
                volume.SetMute(1 if mute else 0, None)
            await self._log_audit("set_system_volume", f"level={level},mute={mute}", "executed")
            return {"ok": True, "level": level, "mute": mute}
        except Exception as exc:
            await self._log_audit("set_system_volume", f"level={level},mute={mute}", "failed", str(exc))
            return {"ok": False, "error": f"Volume control unavailable: {exc}"}

    async def request_confirmation(
        self,
        action: str,
        target: str,
        description: str,
        callback: Callable[[], Awaitable[dict[str, Any]]],
    ) -> dict[str, Any]:
        """Queue a sensitive action for explicit user confirmation."""
        cid = str(uuid.uuid4())[:8]
        self._pending_confirmations[cid] = {
            "id": cid,
            "action": action,
            "target": target,
            "description": description,
            "callback": callback,
        }
        await self._log_audit(action, target, "pending_confirm", description)
        payload = {"id": cid, "action": action, "target": target, "description": description}
        await self.bus.emit("confirmation_required", confirmation=payload)
        return {
            "ok": True,
            "confirmation_required": True,
            "pending_confirmation": payload,
        }

    async def resolve_confirmation(self, confirmation_id: str, approved: bool) -> dict[str, Any]:
        entry = self._pending_confirmations.pop(confirmation_id, None)
        if entry is None:
            return {"ok": False, "error": "Confirmation request not found or already resolved."}
        if not approved:
            await self._log_audit(entry["action"], entry["target"], "denied", "User declined")
            return {"ok": True, "approved": False, "message": "Action cancelled by user."}
        result = await entry["callback"]()
        await self._log_audit(entry["action"], entry["target"], "executed", "User approved")
        return {"ok": True, "approved": True, "result": result}
