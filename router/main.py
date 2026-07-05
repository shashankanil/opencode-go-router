from __future__ import annotations

from typing import Any
from uuid import uuid4

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from router.console_static import mount_console

from router.admin_api import router as admin_router
from router.classifier import classify_request, detect_files, detect_override, messages_text
from router.classify_explain import explain_classification
from router.config import effective_quota_mode, load_config, log_path, router_api_key
from router.logging_utils import log_decision
from router.routing import resolve_routing_decision
from router.upstream import post_chat, stream_chat

app = FastAPI(title="OpenCode Go Router", version="0.1.0")

mount_console(app)


async def require_local_key(authorization: str | None = Header(default=None)) -> None:
    expected = router_api_key()
    if not expected:
        return
    if authorization == f"Bearer {expected}":
        return
    raise HTTPException(status_code=401, detail="Invalid router API key")

app.include_router(admin_router, dependencies=[Depends(require_local_key)])


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/models", dependencies=[Depends(require_local_key)])
async def models() -> dict[str, Any]:
    return {
        "object": "list",
        "data": [
            {
                "id": "auto",
                "object": "model",
                "created": 0,
                "owned_by": "opencode-go-router",
            }
        ],
    }


@app.post("/v1/chat/completions", dependencies=[Depends(require_local_key)])
async def chat_completions(request: Request) -> JSONResponse:
    body: dict[str, Any] = await request.json()
    config = load_config()
    classification = classify_request(body, config)
    text, latest_user = messages_text(body.get("messages") or [])
    files = detect_files(text)
    override = detect_override(latest_user, config)
    explained = explain_classification(
        text, latest_user, files, classification.token_count, override, config
    )
    decision, route_meta = await resolve_routing_decision(
        classification,
        config,
        effective_quota_mode(config),
        latest_user_text=latest_user,
        rules_fired=explained.rules_fired,
    )
    request_id = request.headers.get("x-request-id") or str(uuid4())
    log_decision(log_path(), classification, decision, request_id, extra=route_meta)

    headers = {
        "x-router-model": decision.model,
        "x-router-task": decision.task_type,
        "x-router-complexity": decision.complexity,
        "x-router-risk": decision.risk,
        "x-router-mode": str(route_meta.get("router_mode", "")),
    }
    if route_meta.get("agent_skip_reason"):
        headers["x-router-agent-skipped"] = str(route_meta["agent_skip_reason"])

    if body.get("stream") is True:
        response = await stream_chat(body, decision.model, decision.fallback_model)
        response.headers.update(headers)
        return response  # type: ignore[return-value]

    upstream_response = await post_chat(body, decision.model, decision.fallback_model)
    content_type = upstream_response.headers.get("content-type", "")
    if upstream_response.status_code >= 400:
        raise HTTPException(status_code=upstream_response.status_code, detail=upstream_response.text)
    if "application/json" in content_type:
        return JSONResponse(upstream_response.json(), headers=headers)
    return JSONResponse({"raw": upstream_response.text}, headers=headers)


def run() -> None:
    import os

    host = os.getenv("ROUTER_HOST", "127.0.0.1")
    port = int(os.getenv("ROUTER_PORT", "8787"))
    uvicorn.run("router.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    run()

