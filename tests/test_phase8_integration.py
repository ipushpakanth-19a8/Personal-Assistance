"""Phase 8 tests: End-to-End Integration across Brain, Automation, Scheduler, and API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from edward.config import Settings
from main import build_runtime_services


@pytest.mark.asyncio
async def test_full_end_to_end_integration(tmp_path):
    approved = tmp_path / "Workspace"
    approved.mkdir()
    settings = Settings(
        edward_db_path=str(tmp_path / "e2e.db"),
        edward_llm_provider="local_fallback",
        edward_approved_folders=str(approved),
    )
    services = await build_runtime_services(settings)
    app = services["app"]

    with TestClient(app) as client:
        # 1. Health check
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "online"

        # 2. System status
        sys_resp = client.get("/api/system/status")
        assert sys_resp.status_code == 200
        assert "cpu_percent" in sys_resp.json()

        # 3. Chat -> Brain -> Tool (system performance)
        chat_resp = client.post("/api/chat", json={"message": "Check my computer performance"})
        assert chat_resp.status_code == 200
        data = chat_resp.json()
        assert "CPU" in data["reply"]

        # 4. Chat -> Reminder creation
        rem_resp = client.post(
            "/api/chat",
            json={"message": "Remind me to study DSA", "conversation_id": data["conversation_id"]},
        )
        assert rem_resp.status_code == 200
        assert "Reminder set" in rem_resp.json()["reply"]

        # 5. Voice settings update
        vs = client.post("/api/voice/settings", json={"mic_muted": True, "tts_speed": 1.1})
        assert vs.status_code == 200
        assert vs.json()["mic_muted"] is True

    services["watcher"].stop()
    await services["db"].close()
