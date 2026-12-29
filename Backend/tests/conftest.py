import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import get_session
from app.infrastructure.database import Base, build_engine
from app.infrastructure.settings import settings
from app.main import create_app


@pytest.fixture
def environment(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "run_worker", False)
    monkeypatch.setattr(settings, "analysis_provider", "stub")
    monkeypatch.setattr(
        settings, "jwt_secret", "careerflow-test-only-signing-secret-with-at-least-32-bytes"
    )
    monkeypatch.setattr(settings, "seed_demo", False)
    monkeypatch.setattr(settings, "hh_enabled", False)
    test_url = os.environ.get("TEST_DATABASE_URL")
    if test_url and not test_url.rsplit("/", 1)[-1].endswith("_test"):
        raise ValueError("TEST_DATABASE_URL должен указывать на отдельную БД с окончанием _test")
    engine = build_engine(test_url or "sqlite:///" + str(tmp_path / "test.db"))
    if test_url:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    app = create_app()

    def session_dependency():
        with factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_dependency
    yield app, factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(environment):
    with TestClient(environment[0]) as client:
        yield client


@pytest.fixture
def authenticated(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "first@example.com",
            "password": "StrongPassword42!",
            "name": "Первый пользователь",
        },
    )
    assert response.status_code == 201
    return client
