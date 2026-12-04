"""Conversation history and user-approved long-term memory."""

from __future__ import annotations

from sqlalchemy import select

from edward.database import Conversation, DatabaseManager, MemoryItem, Message


class MemoryManager:
    """Manages persistent conversations and approved long-term memories."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def get_or_create_conversation(self, conversation_id: int | None = None, title: str = "EDWARD Session") -> int:
        async with self.db.session_factory() as session:
            if conversation_id is not None:
                existing = await session.get(Conversation, conversation_id)
                if existing is not None:
                    return existing.id
            conv = Conversation(title=title)
            session.add(conv)
            await session.commit()
            await session.refresh(conv)
            return conv.id

    async def add_message(self, conversation_id: int, role: str, content: str, source: str = "text") -> Message:
        async with self.db.session_factory() as session:
            msg = Message(conversation_id=conversation_id, role=role, content=content, source=source)
            session.add(msg)
            await session.commit()
            await session.refresh(msg)
            return msg

    async def get_recent_messages(self, conversation_id: int, limit: int = 20) -> list[dict[str, str]]:
        async with self.db.session_factory() as session:
            stmt = (
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.id.desc())
                .limit(limit)
            )
            rows = (await session.execute(stmt)).scalars().all()
            rows.reverse()
            return [{"role": r.role, "content": r.content} for r in rows]

    async def save_memory(
        self, key: str, value: str, category: str = "preference", approved: bool = True
    ) -> MemoryItem:
        async with self.db.session_factory() as session:
            stmt = select(MemoryItem).where(MemoryItem.key == key)
            existing = (await session.execute(stmt)).scalar_one_or_none()
            if existing is not None:
                existing.value = value
                existing.category = category
                existing.approved = approved
                await session.commit()
                await session.refresh(existing)
                return existing
            item = MemoryItem(key=key, value=value, category=category, approved=approved)
            session.add(item)
            await session.commit()
            await session.refresh(item)
            return item

    async def list_memories(self, only_approved: bool = True) -> list[MemoryItem]:
        async with self.db.session_factory() as session:
            stmt = select(MemoryItem)
            if only_approved:
                stmt = stmt.where(MemoryItem.approved.is_(True))
            stmt = stmt.order_by(MemoryItem.id.asc())
            return list((await session.execute(stmt)).scalars().all())

    async def get_memory_context(self) -> str:
        memories = await self.list_memories(only_approved=True)
        if not memories:
            return "No saved user preferences yet."
        lines = [f"- [{m.category}] {m.key}: {m.value}" for m in memories]
        return "\n".join(lines)
