from router.classifier import classify_request
from router.config import merge_raw_config, RouterConfig


def body(text: str) -> dict:
    return {"model": "auto", "messages": [{"role": "user", "content": text}]}


def test_partial_task_rule_keeps_default_file_extensions():
    raw = {
        "models": {"cheap": ["deepseek-v4-flash"]},
        "routes": {
            "unknown": {"default": "deepseek-v4-flash", "protected": False},
            "ui_frontend": {"default": "glm-5.2", "protected": True},
            "react_component": {"default": "glm-5.2", "protected": True},
        },
        "classifier": {
            "task_rules": {
                "ui_frontend": {"keywords": ["ui", "dashboard"]},
            },
        },
    }
    merged = merge_raw_config(raw)
    ui = merged["classifier"]["task_rules"]["ui_frontend"]
    assert ".tsx" in ui["file_extensions"]
    assert ui["visual_keywords"]

    config = RouterConfig.model_validate(merged)
    result = classify_request(
        body("Polish layout in App.tsx responsive tailwind"),
        config,
    )
    assert result.task_type == "ui_frontend"