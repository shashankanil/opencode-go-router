from __future__ import annotations

from router.config import RouterConfig
from router.types import Classification


def apply_quota(
    model: str,
    classification: Classification,
    config: RouterConfig,
    mode_name: str,
    cost_saving: float = 0.0,
) -> tuple[str, str]:
    mode = config.quota_modes.get(mode_name) or config.quota_modes.get("normal")
    route = config.routes.get(classification.task_type) or config.routes["unknown"]
    if not mode or route.protected or classification.risk in {"high", "dangerous"}:
        return model, "quota:unchanged"
    cheap = (config.models.get("cheap") or [model])[0]
    balanced = (config.models.get("balanced") or [cheap])[0]

    effective_cheap_only = bool(mode.cheap_only_unprotected)
    effective_downgrade = bool(mode.downgrade_unprotected)
    if cost_saving >= 0.66:
        effective_cheap_only = True
    elif cost_saving >= 0.33:
        effective_downgrade = True

    if effective_cheap_only:
        return cheap, f"quota:{mode_name}:cheap-only-unprotected"
    if effective_downgrade:
        return cheap if model != cheap else balanced, f"quota:{mode_name}:downgrade-unprotected"
    return model, "quota:unchanged"