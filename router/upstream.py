from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import HTTPException
from starlette.responses import StreamingResponse

from router.config import upstream_api_key, upstream_base_url

RETRYABLE_STATUS = {400, 429, 503, 529}


def upstream_headers() -> dict[str, str]:
    headers = {"content-type": "application/json"}
    key = upstream_api_key()
    if key:
        headers["authorization"] = f"Bearer {key}"
    return headers


def with_model(body: dict[str, Any], model: str) -> dict[str, Any]:
    forwarded = dict(body)
    forwarded["model"] = model
    return forwarded


async def post_chat(body: dict[str, Any], model: str, fallback_model: str | None = None) -> httpx.Response:
    url = f"{upstream_base_url()}/chat/completions"
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(url, headers=upstream_headers(), json=with_model(body, model))
        if response.status_code in RETRYABLE_STATUS and fallback_model and fallback_model != model:
            response = await client.post(url, headers=upstream_headers(), json=with_model(body, fallback_model))
        return response

async def post_router_agent(
    *,
    model: str,
    system: str,
    user_json: str,
    timeout_ms: int,
    max_tokens: int,
    temperature: float,
) -> httpx.Response:
    if model == "auto":
        raise ValueError("router agent model must be literal, not auto")
    url = f"{upstream_base_url()}/chat/completions"
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_json},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    timeout = httpx.Timeout(timeout_ms / 1000.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        return await client.post(url, headers=upstream_headers(), json=body)


async def stream_chat(body: dict[str, Any], model: str, fallback_model: str | None = None) -> StreamingResponse:
    url = f"{upstream_base_url()}/chat/completions"
    selected_model = model

    async def iterator() -> AsyncIterator[bytes]:
        nonlocal selected_model
        async with httpx.AsyncClient(timeout=None) as client:
            request = client.build_request("POST", url, headers=upstream_headers(), json=with_model(body, model))
            response = await client.send(request, stream=True)
            if response.status_code in RETRYABLE_STATUS and fallback_model and fallback_model != model:
                await response.aclose()
                selected_model = fallback_model
                request = client.build_request("POST", url, headers=upstream_headers(), json=with_model(body, fallback_model))
                response = await client.send(request, stream=True)
            if response.status_code >= 400:
                detail = await response.aread()
                await response.aclose()
                raise HTTPException(status_code=response.status_code, detail=detail.decode("utf-8", "replace"))
            async for chunk in response.aiter_bytes():
                yield chunk
            await response.aclose()

    return StreamingResponse(iterator(), media_type="text/event-stream", headers={"x-router-upstream-model": selected_model})

