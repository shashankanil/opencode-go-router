from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

TaskType = Literal[
    "ui_frontend",
    "react_component",
    "css_tailwind",
    "backend_api",
    "database",
    "debugging",
    "test_generation",
    "refactor",
    "repo_wide",
    "architecture",
    "security_auth",
    "devops_infra",
    "documentation",
    "explanation",
    "writing",
    "unknown",
]

Complexity = Literal["tiny", "small", "medium", "hard", "repo_wide", "failure_recovery"]
Risk = Literal["low", "medium", "high", "dangerous"]


@dataclass(frozen=True)
class Override:
    prefix: str
    model: str | None = None
    task_type: TaskType | None = None
    auto: bool = False


@dataclass(frozen=True)
class Classification:
    task_type: TaskType
    complexity: Complexity
    risk: Risk
    token_count: int
    files_count: int
    files: tuple[str, ...]
    override: Override | None = None


@dataclass(frozen=True)
class RoutingDecision:
    model: str
    task_type: TaskType
    complexity: Complexity
    risk: Risk
    quota_mode: str
    reason: str
    fallback_model: str | None


OpenAIRequest = dict[str, Any]

