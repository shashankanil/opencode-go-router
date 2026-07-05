from __future__ import annotations

from router.classify_explain import RuleHit
from router.types import Classification


def _task_hit_detail(rules_fired: list[RuleHit]) -> str | None:
    for hit in rules_fired:
        if hit.rule.startswith("task:") and hit.rule != "task:unknown":
            return hit.detail
    return None


def deterministic_confidence(rules_fired: list[RuleHit], classification: Classification) -> float:
    if classification.override and not classification.override.auto:
        return 1.0

    for hit in rules_fired:
        if hit.rule == "task:unknown":
            return 0.35

    detail = _task_hit_detail(rules_fired)
    if detail is None:
        return 0.50

    if detail.startswith("keyword:"):
        return 0.85
    if detail.startswith("file+visual:"):
        return 0.80
    if detail == "file_extension":
        return 0.65

    return 0.50