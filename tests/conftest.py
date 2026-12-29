import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

test_db_path = os.path.join(tempfile.gettempdir(), f"intelligentassist-{uuid.uuid4().hex}.db")
os.environ["DATABASE_URL"] = f"sqlite:///{test_db_path.replace(os.sep, '/')}"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-thirty-two-characters"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["AUTO_CREATE_TABLES"] = "true"

from app.config import get_settings

get_settings.cache_clear()

from app.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def register_user(client):
    def register(email="test@example.com", password="a-secure-password"):
        response = client.post(
            "/api/auth/register", json={"email": email, "password": password}
        )
        assert response.status_code == 201
        body = response.json()
        return body["access_token"], body["user"]["id"]

    return register
