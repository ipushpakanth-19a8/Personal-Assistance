"""EDWARD AI Conversation Engine."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from edward.brain.llm_client import LLMClient
from edward.brain.memory import MemoryManager
from edward.brain.tools import TOOL_DEFINITIONS, ToolDispatcher
from edward.config import Settings
from edward.database import DatabaseManager
from edward.event_bus import AssistantState, EventBus


EDWARD_SYSTEM_PROMPT = """You are EDWARD, a warm, friendly, JARVIS-inspired personal AI companion running on the user's Windows computer.

Personality & Voice Conversation Style:
- Warm, encouraging, friendly, confident, and natural — like a supportive engineering partner.
- Keep spoken answers concise, clear, and conversational; give rich detail when explaining concepts.
- Remember conversation context, follow-up questions, and references to previous sentences without repeating greetings.

Security & Honesty:
- Never fabricate tool results, file contents, or system metrics.
- Only use the provided allowlisted tools to interact with the user's computer.
- If a tool reports that confirmation is required, ask the user clearly for confirmation.
- When presenting external information (weather, news, search), always mention the source.

Current Local Time: {current_time}
User-Approved Long-Term Memory:
{memory_context}
"""


class EdwardBrain:
    """Orchestrates conversation context, LLM reasoning, and tool execution."""

    def __init__(
        self,
        settings: Settings,
        db: DatabaseManager,
        bus: EventBus,
        automation: Any = None,
        scheduler: Any = None,
        intelligence: Any = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self.bus = bus
        self.memory = MemoryManager(db)
        self.llm = LLMClient(settings)
        self.dispatcher = ToolDispatcher(
            memory=self.memory,
            automation=automation,
            scheduler=scheduler,
            intelligence=intelligence,
        )

    async def process_message(
        self,
        user_text: str,
        conversation_id: int | None = None,
        source: str = "text",
    ) -> dict[str, Any]:
        conv_id = await self.memory.get_or_create_conversation(conversation_id)
        await self.memory.add_message(conv_id, "user", user_text, source=source)
        await self.bus.emit("message", role="user", content=user_text, source=source, conversation_id=conv_id)
        await self.bus.emit("state_changed", state=AssistantState.THINKING.value)

        history = await self.memory.get_recent_messages(conv_id, limit=20)
        memory_ctx = await self.memory.get_memory_context()
        system_prompt = EDWARD_SYSTEM_PROMPT.format(
            current_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            memory_context=memory_ctx,
        )

        executed_tools: list[dict[str, Any]] = []
        pending_confirmation: dict[str, Any] | None = None
        final_reply = ""

        working_messages: list[dict[str, Any]] = list(history)

        try:
            for _ in range(5):
                resp = await self.llm.generate(system_prompt, working_messages, TOOL_DEFINITIONS)
                if not resp.tool_calls:
                    final_reply = resp.text
                    break

                # Execute requested tools
                tool_summaries: list[str] = []
                for tc in resp.tool_calls:
                    result = await self.dispatcher.execute(tc.name, tc.arguments)
                    executed_tools.append({"name": tc.name, "arguments": tc.arguments, "result": result})
                    if result.get("confirmation_required"):
                        pending_confirmation = result.get("pending_confirmation")
                    tool_summaries.append(f"{tc.name} -> {json.dumps(result, default=str)}")

                if resp.provider_used == "local_fallback":
                    # Format a clean natural reply from the tool result
                    final_reply = self._format_local_tool_reply(executed_tools[-1])
                    break

                working_messages.append({"role": "assistant", "content": resp.text or "Executing requested action."})
                working_messages.append({"role": "user", "content": "Tool results:\n" + "\n".join(tool_summaries)})

            if not final_reply:
                final_reply = "Completed your request."

            await self.memory.add_message(conv_id, "assistant", final_reply, source="text")
            await self.bus.emit(
                "message",
                role="assistant",
                content=final_reply,
                conversation_id=conv_id,
                tool_calls=executed_tools,
            )
            await self.bus.emit("state_changed", state=AssistantState.IDLE.value)
            return {
                "conversation_id": conv_id,
                "reply": final_reply,
                "tool_calls": executed_tools,
                "pending_confirmation": pending_confirmation,
            }
        except Exception as exc:
            await self.bus.emit("state_changed", state=AssistantState.ERROR.value, error=str(exc))
            raise

    @staticmethod
    def _format_local_tool_reply(last_tool: dict[str, Any]) -> str:
        name = last_tool["name"]
        res = last_tool["result"]
        if not res.get("ok"):
            return f"I couldn't complete that: {res.get('error', 'unknown error')}."
        if name == "get_current_time":
            return f"It is currently {res['time']} on {res['date']}."
        if name == "get_system_status":
            return (
                f"System status: CPU is at {res['cpu_percent']}%, "
                f"RAM usage is {res['ram_percent']}% ({res['ram_used_gb']}/{res['ram_total_gb']} GB), "
                f"and primary disk usage is {res['disk_percent']}%."
            )
        if name == "open_application":
            return f"Certainly. Opening {res.get('app', 'the application')}."
        if name == "open_website":
            return f"Opening {res.get('url', 'the website')} in your browser."
        if name == "open_folder":
            return f"Opening folder {res.get('path', '')}."
        if name == "create_reminder":
            rem = res.get("reminder", {})
            return f"Reminder set: '{rem.get('message')}' at {rem.get('remind_at')}."
        if name == "get_weather":
            return (
                f"Weather in {res.get('city')}: {res.get('temperature_c')}°C, {res.get('condition')} "
                f"(Source: {res.get('source')})."
            )
        if name == "get_news":
            headlines = res.get("headlines", [])[:3]
            joined = "; ".join(h.get("title", "") for h in headlines)
            return f"Top headlines ({res.get('source')}): {joined}"
        return json.dumps(res, default=str)
