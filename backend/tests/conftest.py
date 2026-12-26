import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TEST_DB = Path(tempfile.gettempdir()) / "url_threat_analyzer_test.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()

os.environ["DATABASE_URL"] = "sqlite:///" + _TEST_DB.as_posix()
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-secret-value-that-is-long-enough"
os.environ["RATE_LIMIT_ENABLED"] = "false"

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Test User",
            "email": "user@example.com",
            "password": "correct-horse-battery",
        },
    )
    if response.status_code == 409:
        response = client.post(
            "/api/auth/login",
            json={"email": "user@example.com", "password": "correct-horse-battery"},
        )
    assert response.status_code in {200, 201}, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
