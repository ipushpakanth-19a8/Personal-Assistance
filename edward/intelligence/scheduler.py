"""Task management, study reminders, notifications, and daily productivity briefings."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from edward.database import DatabaseManager, ReminderItem, TaskItem
from edward.event_bus import EventBus


class TaskReminderScheduler:
    """Manages tasks, reminders, background trigger polling, and daily briefings."""

    def __init__(self, db: DatabaseManager, bus: EventBus, intelligence: Any = None) -> None:
        self.db = db
        self.bus = bus
        self.intelligence = intelligence
        self._running = False
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def create_task(
        self, title: str, description: str = "", priority: str = "normal", due_at: datetime | None = None
    ) -> TaskItem:
        async with self.db.session_factory() as session:
            item = TaskItem(title=title, description=description, priority=priority, due_at=due_at)
            session.add(item)
            await session.commit()
            await session.refresh(item)
        await self.bus.emit("task_updated", action="created", task_id=item.id, title=item.title)
        return item

    async def list_tasks(self) -> list[TaskItem]:
        async with self.db.session_factory() as session:
            stmt = select(TaskItem).order_by(TaskItem.completed.asc(), TaskItem.id.desc())
            return list((await session.execute(stmt)).scalars().all())

    async def complete_task(self, task_id: int) -> bool:
        async with self.db.session_factory() as session:
            item = await session.get(TaskItem, task_id)
            if item is None:
                return False
            item.completed = True
            await session.commit()
        await self.bus.emit("task_updated", action="completed", task_id=task_id)
        return True

    async def create_reminder(self, message: str, remind_at: datetime, category: str = "general") -> ReminderItem:
        if remind_at.tzinfo is None:
            remind_at = remind_at.replace(tzinfo=timezone.utc)
        async with self.db.session_factory() as session:
            rem = ReminderItem(message=message, remind_at=remind_at, category=category)
            session.add(rem)
            await session.commit()
            await session.refresh(rem)
        await self.bus.emit("reminder_created", id=rem.id, message=rem.message, remind_at=rem.remind_at.isoformat())
        return rem

    async def create_reminder_natural(self, message: str, when: str, category: str = "study") -> ReminderItem:
        dt = self.parse_natural_time(when)
        return await self.create_reminder(message=message, remind_at=dt, category=category)

    async def list_reminders(self) -> list[ReminderItem]:
        async with self.db.session_factory() as session:
            stmt = select(ReminderItem).order_by(ReminderItem.triggered.asc(), ReminderItem.remind_at.asc())
            return list((await session.execute(stmt)).scalars().all())

    @staticmethod
    def parse_natural_time(when: str) -> datetime:
        now = datetime.now(timezone.utc)
        lower = when.lower().strip()
        m_rel = re.search(r"in\s+(\d+)\s+(second|seconds|minute|minutes|hour|hours)", lower)
        if m_rel:
            qty = int(m_rel.group(1))
            unit = m_rel.group(2)
            if "second" in unit:
                return now + timedelta(seconds=qty)
            if "minute" in unit:
                return now + timedelta(minutes=qty)
            return now + timedelta(hours=qty)
        try:
            parsed = datetime.fromisoformat(when)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return now + timedelta(minutes=10)

    async def check_due_reminders(self) -> list[ReminderItem]:
        now = datetime.now(timezone.utc)
        triggered: list[ReminderItem] = []
        async with self.db.session_factory() as session:
            stmt = select(ReminderItem).where(ReminderItem.triggered.is_(False))
            rows = (await session.execute(stmt)).scalars().all()
            for rem in rows:
                rem_dt = rem.remind_at if rem.remind_at.tzinfo else rem.remind_at.replace(tzinfo=timezone.utc)
                if rem_dt <= now:
                    rem.triggered = True
                    triggered.append(rem)
            if triggered:
                await session.commit()

        for rem in triggered:
            await self.bus.emit("reminder_triggered", id=rem.id, message=rem.message, category=rem.category)
        return triggered

    async def _poll_loop(self) -> None:
        while self._running:
            try:
                await self.check_due_reminders()
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(5)

    async def get_daily_briefing(self, city: str = "London") -> dict[str, Any]:
        tasks = [t for t in await self.list_tasks() if not t.completed]
        reminders = [r for r in await self.list_reminders() if not r.triggered]
        weather = await self.intelligence.get_weather(city) if self.intelligence else {"ok": False}
        return {
            "date": datetime.now().strftime("%A, %B %d, %Y"),
            "pending_tasks_count": len(tasks),
            "pending_tasks": [{"id": t.id, "title": t.title, "priority": t.priority} for t in tasks[:5]],
            "upcoming_reminders_count": len(reminders),
            "weather": weather,
        }
