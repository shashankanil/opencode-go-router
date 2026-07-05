from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from router.classifier import classify_request, detect_files, detect_override, messages_text, rough_token_count
from router.classify_explain import explain_classification
from router.config import (
    RouterConfig,
    admin_write_enabled,
    config_path,
    effective_quota_mode,
    effective_routing_mode,
    load_config,
    log_path,
    merge_raw_config,
    reload_config,
    save_config,
    upstream_api_key,
)
from router.confidence import deterministic_confidence
from router.agent_eligibility import agent_eligible
from router.routing import choose_model, resolve_routing_decision

router = APIRouter(prefix="/api/admin", tags=["admin"])


class ClassifyBody(BaseModel):
    messages: list[dict[str, Any]] | None = None
    text: str | None = None
    files: list[str] | None = None
    quota_mode: str | None = None


class ConfigApplyBody(BaseModel):
    config: dict[str, Any]


def config_to_dict(config: RouterConfig) -> dict[str, Any]:
    return merge_raw_config(config.model_dump_for_yaml())


def deep_diff(before: dict[str, Any], after: dict[str, Any], path: str = "") -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    keys = set(before) | set(after)
    for key in sorted(keys):
        p = f"{path}.{key}" if path else key
        a = before.get(key)
        b = after.get(key)
        if isinstance(a, dict) and isinstance(b, dict):
            changes.extend(deep_diff(a, b, p))
        elif a != b:
            changes.append({"path": p, "before": a, "after": b})
    return changes


@router.get("/meta")
def admin_meta() -> dict[str, Any]:
    path = config_path()
    cfg = load_config()
    return {
        "version": "0.2.0",
        "config_path": str(path),
        "config_mtime": path.stat().st_mtime if path.exists() else None,
        "quota_mode": effective_quota_mode(cfg),
        "write_enabled": admin_write_enabled(),
        "log_path": str(log_path()),
    }


@router.get("/config")
def get_config() -> dict[str, Any]:
    return {"config": config_to_dict(load_config())}


@router.post("/config/validate")
def validate_config(body: ConfigApplyBody) -> dict[str, Any]:
    try:
        merged = merge_raw_config(body.config)
        RouterConfig.model_validate(merged)
    except Exception as exc:
        return {"valid": False, "error": str(exc)}
    return {"valid": True}


@router.post("/config/diff")
def diff_config(body: ConfigApplyBody) -> dict[str, Any]:
    before = config_to_dict(load_config())
    after = merge_raw_config(body.config)
    return {"changes": deep_diff(before, after)}


@router.put("/config")
def apply_config(body: ConfigApplyBody) -> dict[str, Any]:
    if not admin_write_enabled():
        raise HTTPException(status_code=403, detail="Admin writes disabled (ROUTER_ADMIN_WRITE)")
    before = config_to_dict(load_config())
    merged = merge_raw_config(body.config)
    try:
        config = RouterConfig.model_validate(merged)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    path = save_config(config)
    after = config_to_dict(load_config())
    return {
        "saved": True,
        "path": str(path),
        "changes": deep_diff(before, after),
    }


@router.post("/reload")
def admin_reload() -> dict[str, Any]:
    reload_config()
    return {"reloaded": True}


@router.post("/classify")
def admin_classify(body: ClassifyBody) -> dict[str, Any]:
    config = load_config()
    if body.messages:
        req = {"messages": body.messages}
        text, latest_user = messages_text(body.messages)
        files = detect_files(text)
    elif body.text is not None:
        req = {"messages": [{"role": "user", "content": body.text}]}
        text, latest_user = body.text, body.text
        files = tuple(body.files or detect_files(text))
    else:
        raise HTTPException(status_code=400, detail="messages or text required")

    override = detect_override(latest_user, config)
    token_count = rough_token_count(text)
    classification = classify_request(req, config)
    mode = body.quota_mode or effective_quota_mode(config)
    decision = choose_model(classification, config, mode)
    explained = explain_classification(text, latest_user, files, token_count, override, config)
    rules = [asdict(h) for h in explained.rules_fired]
    return {
        "classification": {
            "task_type": classification.task_type,
            "complexity": classification.complexity,
            "risk": classification.risk,
            "token_count": classification.token_count,
            "files_count": classification.files_count,
            "files": list(classification.files),
            "override": classification.override.prefix if classification.override else None,
        },
        "decision": {
            "model": decision.model,
            "reason": decision.reason,
            "fallback_model": decision.fallback_model,
            "quota_mode": decision.quota_mode,
        },
        "rules_fired": rules,
        "task_precedence": config.classifier.task_precedence,
    }


@router.post("/route-preview")
async def admin_route_preview(body: ClassifyBody) -> dict[str, Any]:
    config = load_config()
    if body.messages:
        req = {"messages": body.messages}
        text, latest_user = messages_text(body.messages)
        files = detect_files(text)
    elif body.text is not None:
        req = {"messages": [{"role": "user", "content": body.text}]}
        text, latest_user = body.text, body.text
        files = tuple(body.files or detect_files(text))
    else:
        raise HTTPException(status_code=400, detail="messages or text required")

    override = detect_override(latest_user, config)
    token_count = rough_token_count(text)
    classification = classify_request(req, config)
    mode = body.quota_mode or effective_quota_mode(config)
    explained = explain_classification(text, latest_user, files, token_count, override, config)
    rules = [asdict(h) for h in explained.rules_fired]
    confidence = deterministic_confidence(explained.rules_fired, classification)
    decision0 = choose_model(classification, config, mode)
    routing_mode = effective_routing_mode(config)
    elig = agent_eligible(
        config=config,
        classification=classification,
        confidence=confidence,
        routing_mode=routing_mode,
    )

    agent_block: dict[str, Any] | None = None
    final_decision = decision0
    note = "agent call skipped when ineligible"

    if not elig.eligible:
        eligibility_out = {"eligible": False, "skip_reason": elig.skip_reason}
    elif not upstream_api_key():
        eligibility_out = {"eligible": False, "skip_reason": "no_upstream_key"}
    else:
        eligibility_out = {"eligible": True, "skip_reason": None}
        final_decision, meta = await resolve_routing_decision(
            classification,
            config,
            mode,
            latest_user_text=latest_user,
            rules_fired=explained.rules_fired,
        )
        if meta.get("agent_chosen_model"):
            agent_block = {
                "suggestion": {
                    "chosen_model": meta.get("agent_chosen_model"),
                    "confidence": meta.get("agent_confidence"),
                    "raw": meta.get("agent_raw"),
                }
            }
        if meta.get("agent_failed"):
            note = "agent call failed; deterministic fallback"

    return {
        "deterministic": {
            "classification": {
                "task_type": classification.task_type,
                "complexity": classification.complexity,
                "risk": classification.risk,
            },
            "decision": {"model": decision0.model, "reason": decision0.reason},
            "confidence": confidence,
            "rules_fired": rules,
        },
        "agent_eligibility": eligibility_out,
        "agent": agent_block,
        "final": {"decision": {"model": final_decision.model, "reason": final_decision.reason}},
        "note": note,
    }




@router.get("/logs")
def admin_logs(limit: int = 100, offset: int = 0) -> dict[str, Any]:
    path = log_path()
    if not path.exists():
        return {"entries": [], "total": 0}
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    rows: list[dict[str, Any]] = []
    for line in reversed(lines):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    total = len(rows)
    page = rows[offset : offset + limit]
    return {"entries": page, "total": total, "offset": offset, "limit": limit}