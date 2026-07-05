from router.agent_eligibility import agent_eligible
from router.config import RouterConfig, merge_raw_config
from router.types import Classification, Override


def _minimal_raw(**overrides: object) -> dict:
    raw = {
        "models": {"cheap": ["deepseek-v4-flash"], "reasoning": ["glm-5.2"]},
        "routes": {
            "unknown": {"default": "deepseek-v4-flash", "protected": False},
            "documentation": {"default": "deepseek-v4-flash", "protected": False},
        },
        "routing_mode": "agent",
        "routing_agent": {"enabled": True, "model": "deepseek-v4-flash"},
    }
    raw.update(overrides)
    return merge_raw_config(raw)


def _classification(**kwargs: object) -> Classification:
    defaults = {
        "task_type": "documentation",
        "complexity": "small",
        "risk": "low",
        "token_count": 50,
        "files_count": 0,
        "files": (),
        "override": None,
    }
    defaults.update(kwargs)
    return Classification(**defaults)  # type: ignore[arg-type]


def test_agent_disabled():
    config = RouterConfig.model_validate(_minimal_raw(routing_agent={"enabled": False}))
    elig = agent_eligible(
        config=config,
        classification=_classification(),
        confidence=0.2,
        routing_mode="agent",
    )
    assert elig.eligible is False
    assert elig.skip_reason == "agent_disabled"


def test_mode_deterministic():
    config = RouterConfig.model_validate(_minimal_raw(routing_mode="deterministic"))
    elig = agent_eligible(
        config=config,
        classification=_classification(),
        confidence=0.2,
        routing_mode="deterministic",
    )
    assert elig.skip_reason == "mode_deterministic"


def test_override_skip():
    config = RouterConfig.model_validate(_minimal_raw())
    ov = Override(prefix="@kimi", model="kimi-k2.7-code", auto=False)
    elig = agent_eligible(
        config=config,
        classification=_classification(override=ov),
        confidence=0.2,
        routing_mode="agent",
    )
    assert elig.skip_reason == "override"


def test_high_confidence_skip():
    config = RouterConfig.model_validate(_minimal_raw())
    elig = agent_eligible(
        config=config,
        classification=_classification(),
        confidence=0.9,
        routing_mode="agent",
    )
    assert elig.skip_reason == "high_confidence"


def test_small_low_risk_skip():
    config = RouterConfig.model_validate(_minimal_raw())
    elig = agent_eligible(
        config=config,
        classification=_classification(token_count=100, risk="low"),
        confidence=0.5,
        routing_mode="agent",
    )
    assert elig.skip_reason == "small_low_risk"


def test_hybrid_not_triggered():
    config = RouterConfig.model_validate(_minimal_raw(routing_mode="hybrid"))
    elig = agent_eligible(
        config=config,
        classification=_classification(task_type="documentation", complexity="small"),
        confidence=0.9,
        routing_mode="hybrid",
    )
    assert elig.skip_reason == "high_confidence"


def test_semantic_uses_hybrid_eligibility():
    config = RouterConfig.model_validate(_minimal_raw(routing_mode="semantic"))
    elig = agent_eligible(
        config=config,
        classification=_classification(task_type="unknown", complexity="small", token_count=3000, risk="medium"),
        confidence=0.4,
        routing_mode="semantic",
    )
    assert elig.eligible is True


def test_agent_mode_eligible_when_ambiguous():
    config = RouterConfig.model_validate(_minimal_raw())
    elig = agent_eligible(
        config=config,
        classification=_classification(task_type="unknown", token_count=5000, risk="medium"),
        confidence=0.35,
        routing_mode="agent",
    )
    assert elig.eligible is True