"""Shared helpers for tools: every tool returns a list[dict] and never raises."""
from __future__ import annotations

import os
from typing import Any

import requests
from dotenv import load_dotenv

# Tools may be imported before config, so load keys here too (idempotent).
load_dotenv()

TIMEOUT = 25


def env(name: str) -> str | None:
    v = os.getenv(name)
    return v.strip() if v and v.strip() else None


def safe(fn):
    """Tools degrade to an empty list instead of killing the graph."""
    def wrapper(*a, **kw) -> list[dict[str, Any]]:
        try:
            return fn(*a, **kw) or []
        except Exception as e:
            print(f"  [tool] {fn.__name__} failed: {str(e)[:80]}")
            return []
    wrapper.__name__ = fn.__name__
    return wrapper


def clip(text: str | None, n: int = 400) -> str:
    t = (text or "").replace("\n", " ").strip()
    return t[:n]


def get(url: str, **kw) -> requests.Response:
    kw.setdefault("timeout", TIMEOUT)
    return requests.get(url, **kw)


def post(url: str, **kw) -> requests.Response:
    kw.setdefault("timeout", TIMEOUT)
    return requests.post(url, **kw)


def render(results: list[dict], limit: int = 8) -> str:
    """Flatten tool results into a compact block for an LLM prompt."""
    if not results:
        return "(no results)"
    lines = []
    for r in results[:limit]:
        title = r.get("title") or r.get("name") or "untitled"
        body = clip(r.get("snippet") or r.get("summary") or r.get("body"), 320)
        url = r.get("url") or ""
        meta = r.get("meta") or ""
        lines.append(f"- {title}{f' [{meta}]' if meta else ''}\n  {body}\n  {url}")
    return "\n".join(lines)
