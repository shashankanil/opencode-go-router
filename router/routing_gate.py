from __future__ import annotations

from router.agent_router import AgentSuggestion
from router.config import RouterConfig
from router.quota import apply_quota
from router.types import Classification, RoutingDecision, TaskType

_TASK_TYPES: set[str] = {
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
}


def apply_agent_gate(
    *,
    suggestion: AgentSuggestion,
    deterministic: RoutingDecision,
    classification: Classification,
    config: RouterConfig,
    quota_mode: str,
) -> tuple[RoutingDecision, list[str]]:
    adjustments: list[str] = []
    task_type: TaskType = (
        suggestion.task_type  # type: ignore[assignment]
        if suggestion.task_type in _TASK_TYPES
        else deterministic.task_type
    )
    if suggestion.task_type not in _TASK_TYPES:
        adjustments.append("gate:invalid-task-type")

    model = suggestion.chosen_model
    reason = f"agent:{suggestion.reason}"
    available = config.available_models()

    if model not in available:
        model = deterministic.model
        adjustments.append("gate:invalid-model")

    policy = config.routing_policy
    bias = config.routing_bias
    strong = set(policy.strong_models)

    if classification.override is None:
        needs_risk_bump = classification.risk == "dangerous" or (
            classification.risk == "high" and bias.safety_strictness >= 0.5
        )
        if needs_risk_bump and model not in strong:
            pref = policy.risk_high_model_preference
            if pref in available:
                model = pref
            elif "kimi-k2.7-code" in available:
                model = "kimi-k2.7-code"
            reason += ":risk-strong"
            adjustments.append("gate:risk-strong")

        model, quota_reason = apply_quota(model, classification, config, quota_mode, bias.cost_saving)
        if quota_reason != "quota:unchanged":
            reason += f":{quota_reason}"
            adjustments.append(f"gate:{quota_reason}")

    route = config.routes.get(task_type) or config.routes["unknown"]
    return (
        RoutingDecision(
            model=model,
            task_type=task_type,
            complexity=classification.complexity,
            risk=classification.risk,
            quota_mode=quota_mode,
            reason=reason,
            fallback_model=route.fallback,
        ),
        adjustments,
    )