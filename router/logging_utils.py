from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from router.types import Classification, RoutingDecision


def log_decision(
    path: Path,
    classification: Classification,
    decision: RoutingDecision,
    request_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row: dict[str, Any] = {
        "ts": datetime.now(UTC).isoformat(),
        "request_id": request_id,
        "model": decision.model,
        "task_type": decision.task_type,
        "complexity": decision.complexity,
        "risk": decision.risk,
        "quota_mode": decision.quota_mode,
        "reason": decision.reason,
        "fallback_model": decision.fallback_model,
        "token_count": classification.token_count,
        "files_count": classification.files_count,
        "files": classification.files,
        "override": classification.override.prefix if classification.override else None,
    }
    if extra:
        row.update(extra)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")

