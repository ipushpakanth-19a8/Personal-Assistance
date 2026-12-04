"""Configurable LLM client supporting Anthropic Claude, OpenAI, Ollama, and Local Fallback."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

from edward.config import Settings


@dataclass
class LLMToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    provider_used: str = "local_fallback"


class LLMClient:
    """Unified async LLM interface with graceful fallback when API keys are absent."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _effective_provider(self) -> str:
        p = self.settings.edward_llm_provider
        if p == "anthropic" and not self.settings.anthropic_api_key:
            return "local_fallback"
        if p == "openai" and not self.settings.openai_api_key:
            return "local_fallback"
        return p

    async def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        provider = self._effective_provider()
        if provider == "anthropic":
            try:
                return await self._call_anthropic(system_prompt, messages, tools)
            except Exception:
                return self._local_fallback(messages)
        if provider == "openai":
            try:
                return await self._call_openai(system_prompt, messages, tools)
            except Exception:
                return self._local_fallback(messages)
        if provider == "ollama":
            try:
                return await self._call_ollama(system_prompt, messages)
            except Exception:
                return self._local_fallback(messages)
        return self._local_fallback(messages)

    async def _call_anthropic(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        import anthropic

        client = anthropic.AsyncAnthropic(api_key=self.settings.anthropic_api_key)
        anthropic_tools = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in tools
        ]
        resp = await client.messages.create(
            model=self.settings.edward_llm_model,
            max_tokens=1024,
            system=system_prompt,
            messages=messages,
            tools=anthropic_tools,
        )
        text_parts: list[str] = []
        tool_calls: list[LLMToolCall] = []
        for block in resp.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(LLMToolCall(id=block.id, name=block.name, arguments=dict(block.input)))
        return LLMResponse(text="\n".join(text_parts).strip(), tool_calls=tool_calls, provider_used="anthropic")

    async def _call_openai(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        import openai

        kwargs: dict[str, Any] = {"api_key": self.settings.openai_api_key}
        if self.settings.openai_base_url:
            kwargs["base_url"] = self.settings.openai_base_url
        client = openai.AsyncOpenAI(**kwargs)
        oai_messages = [{"role": "system", "content": system_prompt}, *messages]
        oai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in tools
        ]
        resp = await client.chat.completions.create(
            model=self.settings.edward_llm_model,
            messages=oai_messages,
            tools=oai_tools,
        )
        choice = resp.choices[0].message
        tool_calls: list[LLMToolCall] = []
        if choice.tool_calls:
            for tc in choice.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                tool_calls.append(LLMToolCall(id=tc.id, name=tc.function.name, arguments=args))
        return LLMResponse(text=choice.content or "", tool_calls=tool_calls, provider_used="openai")

    async def _call_ollama(self, system_prompt: str, messages: list[dict[str, Any]]) -> LLMResponse:
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
        payload = {
            "model": self.settings.edward_llm_model,
            "stream": False,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
        return LLMResponse(text=data.get("message", {}).get("content", ""), provider_used="ollama")

    def _local_fallback(self, messages: list[dict[str, Any]]) -> LLMResponse:
        """Deterministic JARVIS-style intent router when no external API key is configured."""
        last = messages[-1] if messages else {}
        if last.get("role") == "tool_result":
            # Summarize tool output naturally
            raw = last.get("content", "")
            return LLMResponse(text=f"Here is what I found: {raw}", provider_used="local_fallback")

        text = str(last.get("content", "")).strip()
        lower = text.lower()

        if any(g in lower for g in ("hey edward", "hello edward", "hi edward", "good morning", "good evening", "hello", "hi ")):
            return LLMResponse(
                text="Hey! Great to hear from you — all systems are online. How can I help you today?",
                provider_used="local_fallback",
            )
        if any(k in lower for k in ("how are you", "how's it going", "what's up")):
            return LLMResponse(
                text="Doing great and ready to help! How is your day going?",
                provider_used="local_fallback",
            )
        if "what is python" in lower:
            return LLMResponse(
                text="Python is a popular programming language known for its simplicity, readability, and versatility.",
                provider_used="local_fallback",
            )
        if "what can i build" in lower or ("build" in lower and any("python" in str(m.get("content", "")).lower() for m in messages)):
            return LLMResponse(
                text="You can build websites, AI applications, automation tools, desktop apps, and much more with Python.",
                provider_used="local_fallback",
            )
        if "learn python" in lower:
            return LLMResponse(
                text="Excellent! Are you interested in Python for web development, AI, or automation?",
                provider_used="local_fallback",
            )
        if lower.strip(" .!") in ("ai", "artificial intelligence", "machine learning") and any(
            "learn python" in str(m.get("content", "")).lower() for m in messages
        ):
            return LLMResponse(
                text="Great choice! We can start with Python fundamentals and gradually move into machine learning and AI development.",
                provider_used="local_fallback",
            )
        if "how long" in lower and any("ai" in str(m.get("content", "")).lower() or "python" in str(m.get("content", "")).lower() for m in messages):
            return LLMResponse(
                text="It depends on your daily practice. With an hour a day, you can build solid foundations in 6 to 8 weeks.",
                provider_used="local_fallback",
            )
        if "java" in lower:
            return LLMResponse(
                text="Certainly! Java is a widely used object-oriented programming language known for portability and enterprise applications.",
                provider_used="local_fallback",
            )
        if "what are you doing" in lower:
            return LLMResponse(
                text="I'm here and ready to assist you. Would you like me to check your system status or help with something?",
                provider_used="local_fallback",
            )
        if any(k in lower for k in ("time", "date", "what day")):
            return LLMResponse(
                tool_calls=[LLMToolCall(id="local-time", name="get_current_time", arguments={})],
                provider_used="local_fallback",
            )
        if any(k in lower for k in ("performance", "cpu", "ram", "disk", "system status", "memory usage")):
            return LLMResponse(
                tool_calls=[LLMToolCall(id="local-sys", name="get_system_status", arguments={})],
                provider_used="local_fallback",
            )
        m_open = re.search(r"open\s+(.+)", lower)
        if m_open:
            target = m_open.group(1).strip().rstrip(".")
            if any(ext in target for ext in (".com", ".org", ".io", "http", "youtube", "github", "google")):
                return LLMResponse(
                    tool_calls=[LLMToolCall(id="local-web", name="open_website", arguments={"url": target})],
                    provider_used="local_fallback",
                )
            if "folder" in target or "documents" in target or "downloads" in target or "desktop" in target:
                return LLMResponse(
                    tool_calls=[LLMToolCall(id="local-folder", name="open_folder", arguments={"folder_name": target})],
                    provider_used="local_fallback",
                )
            return LLMResponse(
                tool_calls=[LLMToolCall(id="local-app", name="open_application", arguments={"app_name": target})],
                provider_used="local_fallback",
            )
        if "remind me" in lower:
            return LLMResponse(
                tool_calls=[
                    LLMToolCall(
                        id="local-rem",
                        name="create_reminder",
                        arguments={"message": text, "when": "in 10 minutes"},
                    )
                ],
                provider_used="local_fallback",
            )
        if "weather" in lower:
            city = "London"
            m_city = re.search(r"weather\s+(?:in|for)\s+([a-zA-Z\s]+)", lower)
            if m_city:
                city = m_city.group(1).strip().title()
            return LLMResponse(
                tool_calls=[LLMToolCall(id="local-weather", name="get_weather", arguments={"city": city})],
                provider_used="local_fallback",
            )
        if "news" in lower:
            return LLMResponse(
                tool_calls=[LLMToolCall(id="local-news", name="get_news", arguments={"topic": "technology"})],
                provider_used="local_fallback",
            )
        if "machine learning" in lower:
            return LLMResponse(
                text=(
                    "Of course! Machine learning is a branch of artificial intelligence that enables computers "
                    "to learn patterns from data and improve their performance on a task without being explicitly "
                    "programmed for every rule."
                ),
                provider_used="local_fallback",
            )

        return LLMResponse(
            text=(
                f"Got it — '{text}'. I'm currently running in local friendly mode, so I can chat with you, "
                "open apps, check system stats, weather, news, and set reminders. "
                "Whenever you're ready for full AI reasoning, just add an API key or Ollama model in .env!"
            ),
            provider_used="local_fallback",
        )
