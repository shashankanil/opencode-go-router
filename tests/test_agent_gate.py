from router.agent_router import AgentSuggestion
from router.config import RouterConfig, merge_raw_config
from router.routing import choose_model
from router.routing_gate import apply_agent_gate
from router.types import Classification


def _config() -> RouterConfig:
    raw = merge_raw_config(
        {
            "models": {
                "cheap": ["deepseek-v4-flash"],
                "reasoning": ["glm-5.2"],
                "coding": ["kimi-k2.7-code"],
            },
            "routes": {
                "unknown": {"default": "deepseek-v4-flash", "protected": False},
            },
            "routing_policy": {
                "strong_models": ["glm-5.2", "kimi-k2.7-code"],
                "risk_high_model_preference": "glm-5.2",
            },
        }
    )
    return RouterConfig.model_validate(raw)


def test_invalid_model_falls_back():
    config = _config()
    classification = Classification(
        task_type="unknown",
        complexity="small",
        risk="low",
        token_count=100,
        files_count=0,
        files=(),
    )
    deterministic = choose_model(classification, config, "normal")
    suggestion = AgentSuggestion(
        chosen_model="not-a-real-model",
        task_type="unknown",
        reason="test",
        confidence=0.9,
        raw_content="{}",
    )
    decision, adjustments = apply_agent_gate(
        suggestion=suggestion,
        deterministic=deterministic,
        classification=classification,
        config=config,
        quota_mode="normal",
    )
    assert decision.model == deterministic.model
    assert "gate:invalid-model" in adjustments


def test_dangerous_risk_bumps_cheap_suggestion():
    config = _config()
    classification = Classification(
        task_type="unknown",
        complexity="small",
        risk="dangerous",
        token_count=5000,
        files_count=0,
        files=(),
    )
    deterministic = choose_model(classification, config, "normal")
    suggestion = AgentSuggestion(
        chosen_model="deepseek-v4-flash",
        task_type="unknown",
        reason="cheap",
        confidence=0.9,
        raw_content="{}",
    )
    decision, adjustments = apply_agent_gate(
        suggestion=suggestion,
        deterministic=deterministic,
        classification=classification,
        config=config,
        quota_mode="normal",
    )
    assert decision.model in {"glm-5.2", "kimi-k2.7-code"}
    assert any("risk" in a for a in adjustments)