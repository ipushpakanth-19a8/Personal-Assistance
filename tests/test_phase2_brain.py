"""Phase 2 tests: AI Brain, Conversation Memory, and Tool Calling."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from edward.backend.app import create_app
from edward.brain.engine import EdwardBrain
from edward.config import Settings


@pytest.mark.asyncio
async def test_brain_conversation_and_memory(tmp_path):
    db_file = tmp_path / "brain_test.db"
    settings = Settings(edward_db_path=str(db_file), edward_llm_provider="local_fallback")
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()

    brain = EdwardBrain(settings=settings, db=rt.db, bus=rt.bus)
    rt.brain = brain

    # Greeting
    r1 = await brain.process_message("Hey Edward")
    assert "online" in r1["reply"].lower()
    conv_id = r1["conversation_id"]

    # Tool call: current time
    r2 = await brain.process_message("What time is it?", conversation_id=conv_id)
    assert any(tc["name"] == "get_current_time" for tc in r2["tool_calls"])
    assert "currently" in r2["reply"].lower()

    # Long-term memory
    await brain.memory.save_memory("user_name", "Alex", category="profile", approved=True)
    ctx = await brain.memory.get_memory_context()
    assert "Alex" in ctx

    await rt.db.close()


def test_chat_endpoint_with_brain(tmp_path):
    db_file = tmp_path / "brain_api_test.db"
    settings = Settings(edward_db_path=str(db_file), edward_llm_provider="local_fallback")
    app = create_app(settings)
    rt = app.state.runtime
    rt.brain = EdwardBrain(settings=settings, db=rt.db, bus=rt.bus)

    with TestClient(app) as client:
        resp = client.post("/api/chat", json={"message": "Explain machine learning"})
        assert resp.status_code == 200
        body = resp.json()
        assert "machine learning" in body["reply"].lower()
