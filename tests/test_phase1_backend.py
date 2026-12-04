"""Phase 1 tests: Config, Database, EventBus, FastAPI Backend & WebSocket."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from edward.backend.app import create_app
from edward.config import Settings
from edward.event_bus import AssistantState


def test_health_and_websocket(tmp_path):
    db_file = tmp_path / "test_edward.db"
    settings = Settings(edward_db_path=str(db_file), edward_llm_provider="local_fallback")
    app = create_app(settings)

    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "online"
        assert data["app"] == "EDWARD AI"
        assert data["state"] == AssistantState.IDLE.value

        # Test WebSocket receives initial state_changed and responds to ping
        with client.websocket_connect("/ws") as ws:
            init_msg = ws.receive_json()
            assert init_msg["type"] == "state_changed"
            assert init_msg["state"] == "idle"
            ws.send_json({"type": "ping"})
            pong = ws.receive_json()
            assert pong["type"] == "pong"
