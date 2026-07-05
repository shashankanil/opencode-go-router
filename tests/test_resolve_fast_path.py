import pytest
import respx
from httpx import Response

from router.classifier import classify_request
from router.classify_explain import explain_classification
from router.config import RouterConfig, merge_raw_config
from router.routing import resolve_routing_decision


@pytest.mark.asyncio
@respx.mock
async def test_agent_skipped_no_upstream_call():
    raw = merge_raw_config(
        {
            "models": {"cheap": ["deepseek-v4-flash"]},
            "routes": {
                "documentation": {"default": "deepseek-v4-flash", "protected": False},
                "unknown": {"default": "deepseek-v4-flash", "protected": False},
            },
            "routing_mode": "agent",
            "routing_agent": {"enabled": True, "model": "deepseek-v4-flash"},
        }
    )
    config = RouterConfig.model_validate(raw)
    body = {"messages": [{"role": "user", "content": "Update the README docs"}]}
    classification = classify_request(body, config)
    text, latest_user = "Update the README docs", "Update the README docs"
    explained = explain_classification(text, latest_user, (), classification.token_count, None, config)
    route = respx.post("https://opencode.ai/zen/go/v1/chat/completions").mock(
        return_value=Response(200, json={"choices": [{"message": {"content": "{}"}}]})
    )
    decision, meta = await resolve_routing_decision(
        classification,
        config,
        "normal",
        latest_user_text=latest_user,
        rules_fired=explained.rules_fired,
    )
    assert meta.get("agent_skip_reason") in {"high_confidence", "small_low_risk"}
    assert route.called is False
    assert decision.model == "deepseek-v4-flash"