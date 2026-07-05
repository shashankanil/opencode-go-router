from router.classifier import classify_request
from router.config import load_config
from router.routing import choose_model


def body(text: str) -> dict:
    return {"model": "auto", "messages": [{"role": "user", "content": text}]}


def test_docs_route_unchanged_with_default_config():
    config = load_config()
    assert config.routing_agent.enabled is False
    classification = classify_request(body("Update the README docs"), config)
    decision = choose_model(classification, config, "normal")
    assert decision.model == "deepseek-v4-flash"