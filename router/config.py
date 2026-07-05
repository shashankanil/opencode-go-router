from __future__ import annotations

import os
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from router.defaults import (
    COMPLEXITY_DEFAULTS,
    RISK_DEFAULTS,
    ROUTING_BIAS_DEFAULTS,
    ROUTING_POLICY_DEFAULTS,
    TASK_PRECEDENCE,
    TASK_RULES,
    FAST_PATH_DEFAULTS,
    HYBRID_DEFAULTS,
    ROUTING_AGENT_DEFAULTS,
    ROUTING_MODE_DEFAULT,
)


class RouteConfig(BaseModel):
    default: str
    fallback: str | None = None
    protected: bool = False


class QuotaModeConfig(BaseModel):
    downgrade_unprotected: bool = False
    cheap_only_unprotected: bool = False


class TaskTypeRule(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    file_extensions: list[str] = Field(default_factory=list)
    visual_keywords: list[str] = Field(default_factory=list)


class ComplexityConfig(BaseModel):
    failure_recovery_phrases: list[str] = Field(default_factory=list)
    failure_recovery_min_count: int = 2
    repo_wide_keywords: list[str] = Field(default_factory=list)
    medium_keywords: list[str] = Field(default_factory=list)
    token_tiny_max: int = 4000
    token_medium_min: int = 15000
    token_hard_min: int = 60000
    token_repo_wide_min: int = 180000
    files_hard_min: int = 4
    files_repo_wide_min: int = 8


class RiskConfig(BaseModel):
    dangerous_keywords: list[str] = Field(default_factory=list)
    high_keywords: list[str] = Field(default_factory=list)
    medium_keywords: list[str] = Field(default_factory=list)


class ClassifierConfig(BaseModel):
    task_precedence: list[str] = Field(default_factory=list)
    task_rules: dict[str, TaskTypeRule] = Field(default_factory=dict)
    complexity: ComplexityConfig = Field(default_factory=ComplexityConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)


class RoutingBiasConfig(BaseModel):
    visual_quality: float = 0.0
    debug_depth: float = 0.0
    cost_saving: float = 0.0
    safety_strictness: float = 0.9


class RoutingPolicyConfig(BaseModel):
    strong_models: list[str] = Field(default_factory=list)
    complexity_repo_wide_model: str = "kimi-k2.7-code"
    complexity_exceptions: list[str] = Field(default_factory=list)
    risk_high_model_preference: str = "glm-5.2"


RoutingMode = Literal["deterministic", "hybrid", "agent", "semantic"]


class RoutingAgentConfig(BaseModel):
    enabled: bool = False
    model: str = "deepseek-v4-flash"
    timeout_ms: int = 5000
    max_output_tokens: int = 256
    temperature: float = 0.1
    max_user_chars: int = 4000
    fallback_to_deterministic: bool = True


class FastPathConfig(BaseModel):
    skip_agent_when_override: bool = True
    min_confidence: float = 0.75
    max_tokens_for_skip: int = 2000
    require_low_risk_for_token_skip: bool = True


class HybridConfig(BaseModel):
    confidence_below: float = 0.6
    task_types: list[str] = Field(default_factory=lambda: ["unknown"])
    complexity_in: list[str] = Field(default_factory=lambda: ["repo_wide", "failure_recovery"])


class RuntimeConfig(BaseModel):
    quota_mode: str | None = None


class RouterConfig(BaseModel):
    models: dict[str, list[str]]
    routes: dict[str, RouteConfig]
    fallback_chains: dict[str, list[str]] = Field(default_factory=dict)
    quota_modes: dict[str, QuotaModeConfig] = Field(default_factory=dict)
    overrides: dict[str, dict[str, str | None]] = Field(default_factory=dict)
    classifier: ClassifierConfig = Field(default_factory=ClassifierConfig)
    routing_bias: RoutingBiasConfig = Field(default_factory=RoutingBiasConfig)
    routing_policy: RoutingPolicyConfig = Field(default_factory=RoutingPolicyConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
    routing_mode: RoutingMode = ROUTING_MODE_DEFAULT
    routing_agent: RoutingAgentConfig = Field(default_factory=RoutingAgentConfig)
    fast_path: FastPathConfig = Field(default_factory=FastPathConfig)
    hybrid: HybridConfig = Field(default_factory=HybridConfig)
    model_cards: dict[str, str] = Field(default_factory=dict)

    def available_models(self) -> set[str]:
        values: set[str] = set()
        for models in self.models.values():
            values.update(models)
        for route in self.routes.values():
            values.add(route.default)
            if route.fallback:
                values.add(route.fallback)
        return values

    def model_dump_for_yaml(self) -> dict[str, Any]:
        return self.model_dump(mode="python", exclude_none=True)


def _deep_merge_dict(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(base)
    for key, value in overlay.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge_dict(out[key], value)
        else:
            out[key] = value
    return out

def _merge_task_rule(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Per-field merge: partial API/YAML overrides keep default file_extensions / visual_keywords."""
    out = deepcopy(base)
    for key in ("keywords", "file_extensions", "visual_keywords"):
        if key in overlay:
            out[key] = deepcopy(overlay[key])
    return out


def merge_raw_config(raw: dict[str, Any]) -> dict[str, Any]:
    """Fill missing classifier / bias / policy from code defaults (backward compatible)."""
    merged = deepcopy(raw)
    classifier_raw = merged.get("classifier") or {}
    if not classifier_raw.get("task_precedence"):
        classifier_raw["task_precedence"] = list(TASK_PRECEDENCE)
    rules = dict(classifier_raw.get("task_rules") or {})
    for task, default_rule in TASK_RULES.items():
        if task not in rules:
            rules[task] = deepcopy(default_rule)
        else:
            rules[task] = _merge_task_rule(default_rule, rules[task])
    classifier_raw["task_rules"] = rules
    classifier_raw["complexity"] = _deep_merge_dict(COMPLEXITY_DEFAULTS, classifier_raw.get("complexity") or {})
    classifier_raw["risk"] = _deep_merge_dict(RISK_DEFAULTS, classifier_raw.get("risk") or {})
    merged["classifier"] = classifier_raw
    if "routing_bias" not in raw:
        merged["routing_bias"] = dict(ROUTING_BIAS_DEFAULTS)
    else:
        merged["routing_bias"] = _deep_merge_dict(ROUTING_BIAS_DEFAULTS, merged.get("routing_bias") or {})
    if "routing_policy" not in raw:
        merged["routing_policy"] = dict(ROUTING_POLICY_DEFAULTS)
    else:
        merged["routing_policy"] = _deep_merge_dict(ROUTING_POLICY_DEFAULTS, merged.get("routing_policy") or {})
    if "runtime" not in merged:
        merged["runtime"] = {}
    if "routing_mode" not in merged:
        merged["routing_mode"] = ROUTING_MODE_DEFAULT
    merged["routing_agent"] = _deep_merge_dict(ROUTING_AGENT_DEFAULTS, merged.get("routing_agent") or {})
    agent = merged["routing_agent"]
    if not raw.get("routing_agent", {}).get("model"):
        cheap = (merged.get("models") or {}).get("cheap") or []
        if cheap:
            agent["model"] = cheap[0]
    merged["fast_path"] = _deep_merge_dict(FAST_PATH_DEFAULTS, merged.get("fast_path") or {})
    merged["hybrid"] = _deep_merge_dict(HYBRID_DEFAULTS, merged.get("hybrid") or {})
    if "model_cards" not in merged:
        merged["model_cards"] = {}
    return merged


def env(name: str, default: str | None = None) -> str | None:
    return os.getenv(name, default)


def config_path() -> Path:
    return Path(env("ROUTER_CONFIG_PATH", "config/router.yaml") or "config/router.yaml")


def admin_write_enabled() -> bool:
    return env("ROUTER_ADMIN_WRITE", "true").lower() not in {"0", "false", "no"}


@lru_cache(maxsize=1)
def load_config() -> RouterConfig:
    path = config_path()
    with path.open("r", encoding="utf-8") as handle:
        raw: dict[str, Any] = yaml.safe_load(handle) or {}
    return RouterConfig.model_validate(merge_raw_config(raw))


def reload_config() -> RouterConfig:
    load_config.cache_clear()
    from router.catalog import catalog_cache_clear

    catalog_cache_clear()
    return load_config()


def save_config(config: RouterConfig) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = merge_raw_config(config.model_dump_for_yaml())
    with tmp.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False, default_flow_style=False)
    tmp.replace(path)
    reload_config()
    return path


def upstream_base_url() -> str:
    return (env("OPENCODE_GO_BASE_URL", "https://opencode.ai/zen/go/v1") or "").rstrip("/")


def upstream_api_key() -> str | None:
    return env("OPENCODE_GO_API_KEY")


def router_api_key() -> str | None:
    return env("ROUTER_API_KEY")


def effective_routing_mode(config: RouterConfig | None = None) -> str:
    env_mode = env("ROUTER_ROUTING_MODE")
    if env_mode:
        return env_mode
    cfg = config or load_config()
    return cfg.routing_mode


def effective_quota_mode(config: RouterConfig | None = None) -> str:
    env_mode = env("ROUTER_QUOTA_MODE")
    if env_mode:
        return env_mode
    cfg = config or load_config()
    if cfg.runtime.quota_mode:
        return cfg.runtime.quota_mode
    return "normal"


def log_path() -> Path:
    return Path(env("ROUTER_LOG_PATH", "logs/router-decisions.jsonl") or "logs/router-decisions.jsonl")