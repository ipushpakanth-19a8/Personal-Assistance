"""Fixed allowlist of permitted applications, safe URLs, and approved folder validation."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse


# Fixed allowlist: friendly name -> executable / launch target (no shell=True)
ALLOWED_APPS: dict[str, list[str]] = {
    "chrome": ["chrome.exe"],
    "google chrome": ["chrome.exe"],
    "edge": ["msedge.exe"],
    "microsoft edge": ["msedge.exe"],
    "vscode": ["code.cmd", "Code.exe"],
    "visual studio code": ["code.cmd", "Code.exe"],
    "vs code": ["code.cmd", "Code.exe"],
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "terminal": ["wt.exe", "powershell.exe"],
    "powershell": ["powershell.exe"],
    "task manager": ["taskmgr.exe"],
    "paint": ["mspaint.exe"],
}

KNOWN_WEBSITES: dict[str, str] = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "stackoverflow": "https://stackoverflow.com",
    "wikipedia": "https://www.wikipedia.org",
}


def resolve_allowed_app(app_name: str) -> tuple[str, list[str]] | None:
    key = app_name.lower().strip()
    for prefix in ("open ", "launch ", "start "):
        if key.startswith(prefix):
            key = key[len(prefix) :].strip()
    if key in ALLOWED_APPS:
        return key, ALLOWED_APPS[key]
    return None


def validate_safe_url(raw_url: str) -> str | None:
    cleaned = raw_url.strip()
    lower = cleaned.lower()
    if lower in KNOWN_WEBSITES:
        return KNOWN_WEBSITES[lower]
    if not lower.startswith(("http://", "https://")):
        if "." in cleaned and " " not in cleaned:
            cleaned = f"https://{cleaned}"
        else:
            return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return cleaned


def resolve_approved_folder(folder_name: str, approved_roots: list[Path]) -> Path | None:
    """Resolve a folder name or path strictly within user-approved roots."""
    if not approved_roots:
        return None
    cleaned = folder_name.strip().lower()
    # Match root folder names like 'documents', 'desktop', 'downloads'
    for root in approved_roots:
        if root.name.lower() == cleaned or cleaned in str(root).lower():
            return root
    # Check relative or absolute subpath inside approved roots
    candidate = Path(folder_name).expanduser()
    if candidate.is_absolute():
        resolved = candidate.resolve()
        for root in approved_roots:
            if resolved == root or root in resolved.parents:
                if resolved.exists() and resolved.is_dir():
                    return resolved
    else:
        for root in approved_roots:
            sub = (root / folder_name).resolve()
            if (sub == root or root in sub.parents) and sub.exists() and sub.is_dir():
                return sub
    return None
