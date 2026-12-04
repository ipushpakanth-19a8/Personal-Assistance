"""Structured tool definitions and dispatcher for EDWARD AI."""

from __future__ import annotations

from datetime import datetime
from typing import Any


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "get_current_time",
        "description": "Get the current local date, day of week, and time.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_system_status",
        "description": "Check Windows computer performance: CPU, RAM, disk usage, battery, and OS info.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "open_application",
        "description": "Open an allowlisted Windows application such as chrome, vscode, notepad, calculator, explorer, or terminal.",
        "parameters": {
            "type": "object",
            "properties": {"app_name": {"type": "string", "description": "Application name to launch."}},
            "required": ["app_name"],
        },
    },
    {
        "name": "open_website",
        "description": "Open a safe HTTPS website in the default browser.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "Website URL or domain."}},
            "required": ["url"],
        },
    },
    {
        "name": "open_folder",
        "description": "Open a user-approved folder in Windows File Explorer.",
        "parameters": {
            "type": "object",
            "properties": {"folder_name": {"type": "string", "description": "Folder name or path inside approved folders."}},
            "required": ["folder_name"],
        },
    },
    {
        "name": "search_files",
        "description": "Search for files matching a query inside user-approved folders.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Filename or pattern to search for."}},
            "required": ["query"],
        },
    },
    {
        "name": "set_system_volume",
        "description": "Adjust or mute Windows master audio volume.",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "integer", "description": "Volume percentage 0-100."},
                "mute": {"type": "boolean", "description": "Whether to mute audio."},
            },
            "required": [],
        },
    },
    {
        "name": "create_task",
        "description": "Create a new personal task or to-do item.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "priority": {"type": "string", "enum": ["low", "normal", "high"]},
            },
            "required": ["title"],
        },
    },
    {
        "name": "list_tasks",
        "description": "List current pending and completed tasks.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "create_reminder",
        "description": "Schedule a reminder at a specific ISO datetime or natural time like 'in 10 minutes' or '19:00'.",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "when": {"type": "string", "description": "ISO datetime or relative time like 'in 15 minutes' or '7:00 PM'."},
            },
            "required": ["message", "when"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get current weather information for a city with source attribution.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "City name, e.g., London or New Delhi."}},
            "required": ["city"],
        },
    },
    {
        "name": "get_news",
        "description": "Get latest news headlines on a topic with source attribution.",
        "parameters": {
            "type": "object",
            "properties": {"topic": {"type": "string", "description": "Topic such as technology, AI, or world."}},
            "required": [],
        },
    },
    {
        "name": "save_user_preference",
        "description": "Save a user-approved preference or fact to long-term memory.",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string"},
                "value": {"type": "string"},
                "category": {"type": "string"},
            },
            "required": ["key", "value"],
        },
    },
]


class ToolDispatcher:
    """Executes structured tool calls against EDWARD's subsystems."""

    def __init__(
        self,
        memory: Any,
        automation: Any = None,
        scheduler: Any = None,
        intelligence: Any = None,
    ) -> None:
        self.memory = memory
        self.automation = automation
        self.scheduler = scheduler
        self.intelligence = intelligence

    async def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "get_current_time":
            now = datetime.now()
            return {
                "ok": True,
                "date": now.strftime("%A, %B %d, %Y"),
                "time": now.strftime("%I:%M %p"),
                "iso": now.isoformat(),
            }

        if name == "save_user_preference":
            item = await self.memory.save_memory(
                key=args["key"],
                value=args["value"],
                category=args.get("category", "preference"),
                approved=True,
            )
            return {"ok": True, "saved": {"key": item.key, "value": item.value}}

        if name == "get_system_status":
            if self.automation is None:
                return {"ok": False, "error": "Automation module not attached."}
            return {"ok": True, **self.automation.get_system_status()}

        if name == "open_application":
            if self.automation is None:
                return {"ok": False, "error": "Automation module not attached."}
            return await self.automation.open_application(args["app_name"])

        if name == "open_website":
            if self.automation is None:
                return {"ok": False, "error": "Automation module not attached."}
            return await self.automation.open_website(args["url"])

        if name == "open_folder":
            if self.automation is None:
                return {"ok": False, "error": "Automation module not attached."}
            return await self.automation.open_folder(args["folder_name"])

        if name == "search_files":
            if self.automation is None:
                return {"ok": False, "error": "Automation module not attached."}
            return await self.automation.search_files(args["query"])

        if name == "set_system_volume":
            if self.automation is None:
                return {"ok": False, "error": "Automation module not attached."}
            return await self.automation.set_system_volume(level=args.get("level"), mute=args.get("mute"))

        if name == "create_task":
            if self.scheduler is None:
                return {"ok": False, "error": "Scheduler module not attached."}
            task = await self.scheduler.create_task(
                title=args["title"], priority=args.get("priority", "normal")
            )
            return {"ok": True, "task": {"id": task.id, "title": task.title, "priority": task.priority}}

        if name == "list_tasks":
            if self.scheduler is None:
                return {"ok": False, "error": "Scheduler module not attached."}
            tasks = await self.scheduler.list_tasks()
            return {
                "ok": True,
                "tasks": [{"id": t.id, "title": t.title, "completed": t.completed, "priority": t.priority} for t in tasks],
            }

        if name == "create_reminder":
            if self.scheduler is None:
                return {"ok": False, "error": "Scheduler module not attached."}
            rem = await self.scheduler.create_reminder_natural(message=args["message"], when=args["when"])
            return {"ok": True, "reminder": {"id": rem.id, "message": rem.message, "remind_at": rem.remind_at.isoformat()}}

        if name == "get_weather":
            if self.intelligence is None:
                return {"ok": False, "error": "Intelligence module not attached."}
            return await self.intelligence.get_weather(args.get("city", "London"))

        if name == "get_news":
            if self.intelligence is None:
                return {"ok": False, "error": "Intelligence module not attached."}
            return await self.intelligence.get_news(args.get("topic", "technology"))

        return {"ok": False, "error": f"Unknown tool: {name}"}
