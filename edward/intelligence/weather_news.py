"""External intelligence (Weather & News) with mandatory source attribution."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote_plus

import httpx


WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Light snow",
    95: "Thunderstorm",
}


class IntelligenceService:
    """Fetches weather and news from public APIs with source attribution."""

    async def get_weather(self, city: str = "London") -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                geo = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": city, "count": 1, "language": "en", "format": "json"},
                )
                geo.raise_for_status()
                results = geo.json().get("results") or []
                if not results:
                    return {"ok": False, "error": f"City '{city}' not found."}
                place = results[0]
                lat, lon = place["latitude"], place["longitude"]
                wx = await client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={"latitude": lat, "longitude": lon, "current_weather": "true"},
                )
                wx.raise_for_status()
                cw = wx.json().get("current_weather", {})
                code = cw.get("weathercode", 0)
                return {
                    "ok": True,
                    "city": place.get("name", city),
                    "country": place.get("country", ""),
                    "temperature_c": cw.get("temperature"),
                    "windspeed_kmh": cw.get("windspeed"),
                    "condition": WMO_CODES.get(code, f"Weather code {code}"),
                    "source": "Open-Meteo (https://open-meteo.com)",
                }
        except Exception as exc:
            return {"ok": False, "error": f"Weather lookup failed: {exc}"}

    async def get_news(self, topic: str = "technology", limit: int = 5) -> dict[str, Any]:
        try:
            q = quote_plus(topic)
            url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(url)
                resp.raise_for_status()
            root = ET.fromstring(resp.text)
            headlines: list[dict[str, str]] = []
            for item in root.findall("./channel/item")[:limit]:
                title = item.findtext("title") or ""
                link = item.findtext("link") or ""
                pub = item.findtext("pubDate") or ""
                headlines.append({"title": title, "link": link, "published": pub})
            return {
                "ok": True,
                "topic": topic,
                "headlines": headlines,
                "source": "Google News RSS (https://news.google.com)",
            }
        except Exception as exc:
            return {"ok": False, "error": f"News lookup failed: {exc}"}
