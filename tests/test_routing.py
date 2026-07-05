from router.classifier import classify_request
from router.config import load_config
from router.routing import choose_model


def body(text: str) -> dict:
    return {"model": "auto", "messages": [{"role": "user", "content": text}]}


def test_docs_route_uses_cheap_default():
    config = load_config()
    classification = classify_request(body("Update the README docs"), config)
    decision = choose_model(classification, config, "normal")
    assert decision.model == "deepseek-v4-flash"


def test_repo_wide_uses_kimi_for_non_ui():
    config = load_config()
    classification = classify_request(body("Migrate the entire repo and update all files"), config)
    decision = choose_model(classification, config, "normal")
    assert decision.model == "kimi-k2.7-code"


def test_emergency_quota_cheapens_unprotected_docs():
    config = load_config()
    classification = classify_request(body("Write documentation for this feature"), config)
    decision = choose_model(classification, config, "emergency")
    assert decision.model == "deepseek-v4-flash"

