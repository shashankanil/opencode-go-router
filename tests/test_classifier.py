from router.classifier import classify_request
from router.config import load_config


def body(text: str) -> dict:
    return {"model": "auto", "messages": [{"role": "user", "content": text}]}


def test_detects_ui_frontend_from_visual_prompt():
    result = classify_request(body("Polish this dashboard layout in App.tsx and make it responsive"), load_config())
    assert result.task_type == "ui_frontend"


def test_detects_debugging():
    result = classify_request(body("The test failed with this traceback, please debug"), load_config())
    assert result.task_type == "debugging"
    assert result.complexity == "tiny"


def test_detects_dangerous_risk():
    result = classify_request(body("Run terraform apply against prod and delete all old resources"), load_config())
    assert result.risk == "dangerous"

