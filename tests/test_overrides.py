from router.classifier import classify_request
from router.config import load_config
from router.routing import choose_model


def body(text: str) -> dict:
    return {"model": "auto", "messages": [{"role": "user", "content": text}]}


def test_manual_kimi_override_is_respected():
    config = load_config()
    classification = classify_request(body("@kimi write a short README"), config)
    decision = choose_model(classification, config, "normal")
    assert decision.model == "kimi-k2.7-code"
    assert decision.reason == "override:@kimi"


def test_auto_ignores_override():
    config = load_config()
    classification = classify_request(body("@auto write a short README"), config)
    decision = choose_model(classification, config, "normal")
    assert decision.model == "deepseek-v4-flash"

