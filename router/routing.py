from __future__ import annotations

import time
from typing import Any

from router.agent_eligibility import agent_eligible
from router.agent_router import call_routing_agent
from router.catalog import build_catalog
from router.classify_explain import RuleHit
from router.confidence import deterministic_confidence
from router.config import RouterConfig, effective_routing_mode, upstream_api_key
from router.quota import apply_quota
from router.routing_gate import apply_agent_gate
from router.types import Classification, RoutingDecision


def _choose_model_deterministic(
    classification: Classification, config: RouterConfig, quota_mode: str
) -> RoutingDecision:
    available = config.available_models()
    route = config.routes.get(classification.task_type) or config.routes["unknown"]
    model = route.default
    reason = f"route:{classification.task_type}"
    policy = config.routing_policy
    bias = config.routing_bias
    strong = set(policy.strong_models)

    if classification.override and classification.override.model:
        if classification.override.model in available:
            model = classification.override.model
            reason = f"override:{classification.override.prefix}"
        else:
            reason = f"override-unavailable:{classification.override.prefix}"

    if not classification.override:
        if classification.complexity in {"repo_wide", "failure_recovery"} and classification.task_type not in set(
            policy.complexity_exceptions
        ):
            preferred = policy.complexity_repo_wide_model
            if preferred in available:
                model = preferred
            reason += ":complexity-strong"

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

        if bias.visual_quality >= 0.7 and classification.task_type in {
            "ui_frontend",
            "react_component",
            "css_tailwind",
        }:
            ui_route = config.routes.get("ui_frontend")
            if ui_route and ui_route.default in available:
                model = ui_route.default
                reason += ":bias-visual"

        if bias.debug_depth >= 0.7 and (
            classification.task_type in {"debugging", "repo_wide"}
            or classification.complexity == "failure_recovery"
        ):
            if policy.complexity_repo_wide_model in available:
                model = policy.complexity_repo_wide_model
                reason += ":bias-debug"

        model, quota_reason = apply_quota(model, classification, config, quota_mode, bias.cost_saving)
        if quota_reason != "quota:unchanged":
            reason += f":{quota_reason}"

    fallback = route.fallback
    return RoutingDecision(
        model=model,
        task_type=classification.task_type,
        complexity=classification.complexity,
        risk=classification.risk,
        quota_mode=quota_mode,
        reason=reason,
        fallback_model=fallback,
    )


def choose_model(classification: Classification, config: RouterConfig, quota_mode: str) -> RoutingDecision:
    return _choose_model_deterministic(classification, config, quota_mode)


async def resolve_routing_decision(
    classification: Classification,
    config: RouterConfig,
    quota_mode: str,
    *,
    latest_user_text: str,
    rules_fired: list[RuleHit],
) -> tuple[RoutingDecision, dict[str, Any]]:
    decision0 = _choose_model_deterministic(classification, config, quota_mode)
    confidence = deterministic_confidence(rules_fired, classification)
    routing_mode = effective_routing_mode(config)
    elig = agent_eligible(
        config=config,
        classification=classification,
        confidence=confidence,
        routing_mode=routing_mode,
    )

    meta: dict[str, Any] = {
        "router_mode": routing_mode,
        "agent_eligible": elig.eligible,
        "agent_skip_reason": elig.skip_reason,
        "deterministic_model": decision0.model,
        "deterministic_confidence": confidence,
        "final_model": decision0.model,
    }

    if not elig.eligible:
        return decision0, meta

    if not upstream_api_key():
        meta["agent_skip_reason"] = "no_upstream_key"
        meta["agent_eligible"] = False
        return decision0, meta


    catalog = build_catalog(config)
    override_prefix = classification.override.prefix if classification.override else None
    payload = {
        "latest_user_message": latest_user_text[: config.routing_agent.max_user_chars],
        "detected_files": list(classification.files),
        "estimated_tokens": classification.token_count,
        "files_count": classification.files_count,
        "deterministic": {
            "task_type": decision0.task_type,
            "complexity": decision0.complexity,
            "risk": decision0.risk,
            "model": decision0.model,
            "reason": decision0.reason,
        },
        "override": override_prefix,
    }

    started = time.perf_counter()
    suggestion = await call_routing_agent(config=config, catalog=catalog, payload=payload)
    meta["agent_latency_ms"] = int((time.perf_counter() - started) * 1000)

    if suggestion is None:
        meta["agent_failed"] = True
        if config.routing_agent.fallback_to_deterministic:
            return decision0, meta
        return decision0, meta

    meta["agent_raw"] = suggestion.raw_content[:2000]
    meta["agent_chosen_model"] = suggestion.chosen_model
    meta["agent_confidence"] = suggestion.confidence

    decision1, adjustments = apply_agent_gate(
        suggestion=suggestion,
        deterministic=decision0,
        classification=classification,
        config=config,
        quota_mode=quota_mode,
    )
    meta["gate_adjustments"] = adjustments
    meta["final_model"] = decision1.model
    return decision1, meta