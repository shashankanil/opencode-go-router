from __future__ import annotations

import hashlib
import json
from functools import lru_cache

from router.config import RouterConfig, effective_quota_mode

_BUCKET_BLURBS: dict[str, str] = {
    "cheap": "docs/light tasks",
    "coding": "debug/repo work",
    "reasoning": "ui/security/architecture",
}


def catalog_cache_key(config: RouterConfig) -> str:
    payload = {
        "models": config.models,
        "routes": {k: v.model_dump() for k, v in sorted(config.routes.items())},
        "routing_policy": config.routing_policy.model_dump(),
        "routing_bias": config.routing_bias.model_dump(),
        "overrides": config.overrides,
        "model_cards": config.model_cards,
        "quota_mode": effective_quota_mode(config),
    }
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _build_catalog_uncached(config: RouterConfig) -> str:
    lines: list[str] = []

    lines.append("## Models")
    for bucket, ids in sorted(config.models.items()):
        for model_id in ids:
            lines.append(f"- {model_id} (bucket: {bucket})")

    lines.append("")
    lines.append("## Routes")
    for task_type, route in sorted(config.routes.items()):
        fb = route.fallback or "-"
        lines.append(
            f"- {task_type}: default={route.default}, fallback={fb}, protected={route.protected}"
        )

    lines.append("")
    lines.append("## Policy")
    lines.append(f"- routing_policy: {config.routing_policy.model_dump()}")
    lines.append(f"- routing_bias: {config.routing_bias.model_dump()}")
    lines.append(f"- effective_quota_mode: {effective_quota_mode(config)}")

    lines.append("")
    lines.append("## Overrides")
    for prefix, spec in sorted(config.overrides.items()):
        lines.append(f"- {prefix}: {spec}")

    lines.append("")
    lines.append("## Model cards")
    if config.model_cards:
        for model_id, blurb in sorted(config.model_cards.items()):
            lines.append(f"- {model_id}: {blurb}")
    else:
        for bucket in sorted(config.models.keys()):
            blurb = _BUCKET_BLURBS.get(bucket, "general")
            lines.append(f"- bucket {bucket}: {blurb}")

    lines.append("")
    lines.append("## Instructions")
    lines.append(
        "Output JSON only. chosen_model must be in the Models list. "
        "Prefer route defaults. Respect protected routes under quota."
    )

    return "\n".join(lines)


@lru_cache(maxsize=4)
def _cached_build_catalog(cache_key: str, config_json: str) -> str:
    config = RouterConfig.model_validate(json.loads(config_json))
    return _build_catalog_uncached(config)


def build_catalog(config: RouterConfig) -> str:
    key = catalog_cache_key(config)
    config_json = json.dumps(config.model_dump(mode="python"), sort_keys=True, default=str)
    return _cached_build_catalog(key, config_json)


def catalog_cache_clear() -> None:
    _cached_build_catalog.cache_clear()