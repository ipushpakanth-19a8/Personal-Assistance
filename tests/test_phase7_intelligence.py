"""Phase 7 tests: Tasks, Reminders, Natural Time Parsing, and Daily Briefing."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from edward.backend.app import create_app
from edward.config import Settings
from edward.intelligence.scheduler import TaskReminderScheduler


@pytest.mark.asyncio
async def test_tasks_reminders_and_briefing(tmp_path):
    settings = Settings(edward_db_path=str(tmp_path / "sched.db"))
    app = create_app(settings)
    rt = app.state.runtime
    await rt.db.init_db()

    sched = TaskReminderScheduler(db=rt.db, bus=rt.bus)
    t = await sched.create_task("Study DSA trees", priority="high")
    assert t.id is not None

    tasks = await sched.list_tasks()
    assert len(tasks) == 1
    assert await sched.complete_task(t.id) is True

    # Due reminder triggers immediately
    past = datetime.now(timezone.utc) - timedelta(seconds=5)
    rem = await sched.create_reminder("Time to study DSA", remind_at=past, category="study")
    triggered = await sched.check_due_reminders()
    assert any(r.id == rem.id for r in triggered)

    briefing = await sched.get_daily_briefing()
    assert "date" in briefing
    assert briefing["pending_tasks_count"] == 0

    await rt.db.close()
