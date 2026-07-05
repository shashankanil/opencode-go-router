from __future__ import annotations

import re
from typing import Any

from router.classify_explain import (
    detect_complexity_explain,
    detect_risk_explain,
    detect_task_type_explain,
)
from router.config import RouterConfig
from router.types import Classification, Override, TaskType

FILE_RE = re.compile(
    r"[\w./@-]+\.(?:tsx|jsx|ts|js|vue|svelte|css|scss|html|py|go|rs|java|rb|php|sql|yml|yaml|json|toml|md|env)"
)


def messages_text(messages: list[dict[str, Any]]) -> tuple[str, str]:
    chunks: list[str] = []
    latest_user = ""
    for message in messages:
        content = stringify_content(message.get("content"))
        if content:
            chunks.append(content)
            if message.get("role") == "user":
                latest_user = content
    return "\n".join(chunks), latest_user


def stringify_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return ""


def rough_token_count(text: str) -> int:
    return max(1, len(text) // 4)


def detect_files(text: str) -> tuple[str, ...]:
    return tuple(sorted(set(FILE_RE.findall(text))))


def detect_override(latest_user: str, config: RouterConfig) -> Override | None:
    stripped = latest_user.lstrip()
    match = re.match(r"@([a-zA-Z0-9_-]+)\b", stripped)
    if not match:
        return None
    prefix = f"@{match.group(1).lower()}"
    if prefix == "@auto":
        return Override(prefix=prefix, auto=True)
    raw = config.overrides.get(prefix)
    if not raw:
        return None
    task = raw.get("task_type")
    model = raw.get("model")
    return Override(prefix=prefix, model=model, task_type=task)  # type: ignore[arg-type]


def classify_request(body: dict[str, Any], config: RouterConfig) -> Classification:
    text, latest_user = messages_text(body.get("messages") or [])
    files = detect_files(text)
    override = detect_override(latest_user, config)
    token_count = rough_token_count(text)
    task_type, _ = detect_task_type_explain(text, files, override, config)
    complexity, _ = detect_complexity_explain(text, token_count, len(files), config)
    risk, _ = detect_risk_explain(text, config)
    return Classification(
        task_type=task_type,
        complexity=complexity,  # type: ignore[arg-type]
        risk=risk,  # type: ignore[arg-type]
        token_count=token_count,
        files_count=len(files),
        files=files,
        override=override if override and not override.auto else None,
    )