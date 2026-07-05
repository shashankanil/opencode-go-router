import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from router.agent_router import call_routing_agent
from router.config import RouterConfig, merge_raw_config


def _config() -> RouterConfig:
    raw = merge_raw_config(
        {
            "models": {"cheap": ["deepseek-v4-flash"]},
            "routes": {"unknown": {"default": "deepseek-v4-flash", "protected": False}},
            "routing_agent": {"enabled": True, "model": "deepseek-v4-flash"},
        }
    )
    return RouterConfig.model_validate(raw)


@pytest.mark.asyncio
async def test_call_routing_agent_parses_json():
    config = _config()
    payload = {"latest_user_message": "fix vague bug"}
    content = json.dumps(
        {
            "chosen_model": "deepseek-v4-flash",
            "task_type": "debugging",
            "reason": "debug",
            "confidence": 0.8,
        }
    )
    mock_response = httpx.Response(
        200,
        json={"choices": [{"message": {"content": content}}]},
        request=httpx.Request("POST", "https://example.com"),
    )

    with patch("router.agent_router.post_router_agent", new_callable=AsyncMock) as post:
        post.return_value = mock_response
        result = await call_routing_agent(config=config, catalog="## Models", payload=payload)

    assert result is not None
    assert result.chosen_model == "deepseek-v4-flash"
    assert result.task_type == "debugging"
    post.assert_awaited_once()