from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from router.config import RouterConfig
from router.upstream import post_router_agent

_SYSTEM_PREFIX = (
    "You are a routing agent. Reply with a single JSON object only, no markdown. "
    'Schema: {"chosen_model": string, "task_type": string, "reason": string, "confidence": number 0-1}.'
)


@dataclass(frozen=True)
class AgentSuggestion:
    chosen_model: str
    task_type: str
    reason: str
    confidence: float
    raw_content: str


def _strip_fences(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _parse_suggestion(content: str) -> AgentSuggestion | None:
    try:
        data = json.loads(_strip_fences(content))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    try:
        chosen = str(data["chosen_model"])
        task_type = str(data["task_type"])
        reason = str(data.get("reason", ""))
        confidence = float(data.get("confidence", 0.0))
    except (KeyError, TypeError, ValueError):
        return None
    return AgentSuggestion(
        chosen_model=chosen,
        task_type=task_type,
        reason=reason,
        confidence=confidence,
        raw_content=content,
    )


async def call_routing_agent(
    *,
    config: RouterConfig,
    catalog: str,
    payload: dict[str, Any],
) -> AgentSuggestion | None:
    ra = config.routing_agent
    system = f"{_SYSTEM_PREFIX}\n\n{catalog}"
    user_json = json.dumps(payload, sort_keys=True)
    response = await post_router_agent(
        model=ra.model,
        system=system,
        user_json=user_json,
        timeout_ms=ra.timeout_ms,
        max_tokens=ra.max_output_tokens,
        temperature=ra.temperature,
    )
    if response.status_code >= 400:
        return None
    try:
        body = response.json()
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(content, str):
        return None
    return _parse_suggestion(content)