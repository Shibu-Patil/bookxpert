import os
import tempfile

# Must be set before importing the app (settings/database bind at import time).
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["EMAIL_WORKER_ENABLED"] = "false"   # tests drive the outbox via /email-logs/flush
os.environ["EMAIL_PROVIDER"] = "preview"
os.environ["SECRET_KEY"] = "test-secret-key-with-at-least-32-characters"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def login(client, email, password):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture(scope="session")
def sales(client):
    return {"Authorization": f"Bearer {login(client, 'sales@bookexpert.com', 'Sales@123')}"}


@pytest.fixture(scope="session")
def manager(client):
    return {"Authorization": f"Bearer {login(client, 'manager@bookexpert.com', 'Manager@123')}"}
