"""Structured payload sent to Cognee for remember operations."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ResolvedRememberContent:
    content: str
    url: str | None = None


def build_remember_payload(
    *,
    content: str,
    app_name: str | None = None,
    url: str | None = None,
) -> str:
    payload: dict[str, Any] = {"content": content}
    if app_name:
        payload["appName"] = app_name
    if url:
        payload["url"] = url
    return json.dumps(payload, ensure_ascii=False)
