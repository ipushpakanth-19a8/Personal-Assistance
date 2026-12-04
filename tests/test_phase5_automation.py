"""Phase 5 tests: Allowlist, System Info, Safe Windows Actions, and Audit Log."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from edward.automation.allowlist import resolve_allowed_app, resolve_approved_folder, validate_safe_url
from edward.automation.windows_actions import WindowsAutomation
from edward.backend.app import create_app
from edward.config import Settings
from edward.database import AuditLog


def test_allowlist_and_url_validation(tmp_path):
    assert resolve_allowed_app("chrome") is not None
    assert resolve_allowed_app("Visual Studio Code") is not None
    assert resolve_allowed_app("rm -rf /") is None

    assert validate_safe_url("github") == "https://github.com"
    assert validate_safe_url("file:///C:/Windows/System32") is None
    assert validate_safe_url("javascript:alert(1)") is None

    approved = tmp_path / "ApprovedDocs"
    approved.mkdir()
    outside = tmp_path / "Secret"
    outside.mkdir()
    assert resolve_approved_folder("ApprovedDocs", [approved]) == approved
    assert resolve_approved_folder(str(outside), [approved]) is None


@pytest.mark.asyncio
async def test_automation_audit_and_confirmation(tmp_path):
    approved = tmp_path / "Docs"
    approved.mkdir()
    (approved / "dsa_notes.txt").write_text("hello", encoding="utf-8")

    settings = Settings(
        edward_db_path=str(tmp_path / "auto.db"),
        edward_approved_folders=str(approved),
    )
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()
    auto = WindowsAutomation(settings=settings, db=rt.db, bus=rt.bus)

    status = auto.get_system_status()
    assert "cpu_percent" in status and "ram_percent" in status

    # Dry-run allowlisted app
    res_ok = await auto.open_application("notepad", dry_run=True)
    assert res_ok["ok"] is True

    # Denied non-allowlisted app
    res_bad = await auto.open_application("powershell_evil_script", dry_run=True)
    assert res_bad["ok"] is False

    # File search inside approved folder
    search_res = await auto.search_files("dsa_notes")
    assert search_res["ok"] is True
    assert len(search_res["matches"]) == 1

    # Confirmation workflow
    async def _sensitive_op():
        return {"deleted": False, "simulated": True}

    conf = await auto.request_confirmation("delete_file", "temp.txt", "Confirm delete", _sensitive_op)
    cid = conf["pending_confirmation"]["id"]
    resolved = await auto.resolve_confirmation(cid, approved=True)
    assert resolved["approved"] is True

    async with rt.db.session_factory() as session:
        logs = (await session.execute(select(AuditLog))).scalars().all()
        assert len(logs) >= 4

    await rt.db.close()
