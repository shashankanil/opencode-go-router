from __future__ import annotations

from dataclasses import dataclass

from router.config import RouterConfig
from router.types import Classification


@dataclass(frozen=True)
class AgentEligibility:
    eligible: bool
    skip_reason: str | None


def _hybrid_triggered(
    *,
    config: RouterConfig,
    confidence: float,
    classification: Classification,
) -> bool:
    h = config.hybrid
    if confidence < h.confidence_below:
        return True
    if classification.task_type in h.task_types:
        return True
    if classification.complexity in h.complexity_in:
        return True
    return False


def agent_eligible(
    *,
    config: RouterConfig,
    classification: Classification,
    confidence: float,
    routing_mode: str,
) -> AgentEligibility:
    if not config.routing_agent.enabled:
        return AgentEligibility(False, "agent_disabled")

    if routing_mode == "deterministic":
        return AgentEligibility(False, "mode_deterministic")

    fp = config.fast_path
    if fp.skip_agent_when_override and classification.override and not classification.override.auto:
        return AgentEligibility(False, "override")

    if confidence >= fp.min_confidence:
        return AgentEligibility(False, "high_confidence")

    if classification.token_count < fp.max_tokens_for_skip:
        if not fp.require_low_risk_for_token_skip or classification.risk == "low":
            return AgentEligibility(False, "small_low_risk")

    if routing_mode in ("hybrid", "semantic"):
        if not _hybrid_triggered(config=config, confidence=confidence, classification=classification):
            return AgentEligibility(False, "hybrid_not_triggered")

    return AgentEligibility(True, None)