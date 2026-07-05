from router.classifier import classify_request
from router.config import load_config
from router.routing import choose_model


def body(text: str) -> dict:
    return {"model": "auto", "messages": [{"role": "user", "content": text}]}


def test_high_risk_uses_strong_model():
    config = load_config()
    classification = classify_request(body("Explain this jwt auth permission bug"), config)
    decision = choose_model(classification, config, "normal")
    assert decision.model in {"glm-5.2", "kimi-k2.7-code"}


def test_quota_does_not_downgrade_high_risk():
    config = load_config()
    classification = classify_request(body("Fix stripe payment encryption permissions"), config)
    decision = choose_model(classification, config, "emergency")
    assert decision.model in {"glm-5.2", "kimi-k2.7-code"}

