import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("ROUTER_API_KEY", "test-key")

from router.main import app  # noqa: E402

client = TestClient(app)
AUTH = {"Authorization": "Bearer test-key"}


def test_health_no_auth():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_admin_meta_requires_auth_when_key_set():
    r = client.get("/api/admin/meta")
    assert r.status_code == 401


def test_admin_meta():
    r = client.get("/api/admin/meta", headers=AUTH)
    assert r.status_code == 200
    data = r.json()
    assert data["version"] == "0.2.0"
    assert "config_path" in data


def test_admin_classify():
    r = client.post(
        "/api/admin/classify",
        headers=AUTH,
        json={"text": "debug this failing test traceback"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["classification"]["task_type"] == "debugging"
    assert body["decision"]["model"]
    assert any(h["rule"].startswith("task:") for h in body["rules_fired"])


def test_console_index_served():
    r = client.get("/console/")
    assert r.status_code == 200
    assert "Go Router Console" in r.text or "Signal Router" in r.text
    assert 'id="root"' in r.text or "Load meta" in r.text

def test_admin_config_get():
    r = client.get("/api/admin/config", headers=AUTH)
    assert r.status_code == 200
    assert "routes" in r.json()["config"]