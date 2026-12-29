from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import inspect, select
from test_workflow import setup_documents

from app.domain.entities import RevisionConflict
from app.infrastructure.database import AIUsageRow, AnalysisRow, SQLUnitOfWork
from app.infrastructure.providers import StubGateway
from app.infrastructure.settings import settings
from app.infrastructure.worker import process_one


@pytest.mark.parametrize(
    "change", ["expired", "signature", "audience", "issuer", "type", "missing-exp", "algorithm"]
)
def test_jwt_validation_rejects_invalid_access_tokens(authenticated, change):
    user = authenticated.get("/api/auth/me").json()
    now = datetime.now(UTC)
    claims = {
        "sub": user["id"],
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "type": "access",
    }
    key, algorithm = settings.jwt_secret, "HS256"
    if change == "expired":
        claims["exp"] = now - timedelta(seconds=1)
    if change == "signature":
        key = "another-untrusted-signing-key-32-bytes-long"
    if change == "audience":
        claims["aud"] = "other-app"
    if change == "issuer":
        claims["iss"] = "other-issuer"
    if change == "type":
        claims["type"] = "refresh"
    if change == "missing-exp":
        del claims["exp"]
    if change == "algorithm":
        algorithm = "HS512"
        key = settings.jwt_secret + "padding"
    token = jwt.encode(claims, key, algorithm=algorithm)
    authenticated.cookies.clear()
    authenticated.cookies.set("career_access", token)
    assert authenticated.get("/api/auth/me").status_code == 401


def test_jwt_cookie_and_no_sessions_table(authenticated, environment):
    assert "career_access" in authenticated.cookies
    assert "sessions" not in inspect(environment[1].kw["bind"]).get_table_names()
    response = authenticated.post(
        "/api/auth/login", json={"email": "first@example.com", "password": "StrongPassword42!"}
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert f"max-age={settings.jwt_ttl_minutes * 60}" in cookie


def test_cached_analysis_deduplicates_queue_and_results(authenticated, environment):
    resume, vacancy = setup_documents(authenticated)
    body = {
        "version_id": resume["current_version_id"],
        "vacancy_id": vacancy["id"],
        "external_processing_consent": True,
    }
    first = authenticated.post("/api/analyses", json=body).json()
    second = authenticated.post("/api/analyses", json=body).json()
    assert first["id"] == second["id"]
    assert process_one(environment[1])
    third = authenticated.post("/api/analyses", json=body).json()
    assert third["id"] == first["id"] and third["status"] == "completed"
    assert not process_one(environment[1])
    authenticated.put(
        "/api/vacancies/" + vacancy["id"],
        json={
            **vacancy,
            "description": vacancy["description"] + " Linux",
            "expected_revision": vacancy["row_revision"],
        },
    )
    changed = authenticated.post("/api/analyses", json=body).json()
    assert changed["id"] != first["id"]


def test_actual_row_revision_prevents_lost_update(authenticated, environment):
    resume, vacancy = setup_documents(authenticated)
    with environment[1]() as s1, environment[1]() as s2:
        first, second = SQLUnitOfWork(s1), SQLUnitOfWork(s2)
        owner = authenticated.get("/api/auth/me").json()["id"]
        a = first.vacancies.get(vacancy["id"], owner)
        b = second.vacancies.get(vacancy["id"], a.owner_id)
        a.data["title"] = "Первое изменение"
        first.vacancies.save(a)
        first.commit()
        b.data["title"] = "Потерянное изменение"
        with pytest.raises(RevisionConflict):
            second.vacancies.save(b)
    assert authenticated.get("/api/vacancies").json()[0]["title"] == "Первое изменение"


def test_daily_budget_reservation_and_actual_usage(authenticated, environment, monkeypatch):
    class PaidGateway(StubGateway):
        billable = True
        model = "paid-test"
        last_usage = 170

        def reservation(self, *_):
            return 1000

    gateway = PaidGateway()
    monkeypatch.setattr(settings, "deepseek_api_key", "test-only")
    monkeypatch.setattr(settings, "ai_daily_token_limit", 1200)
    monkeypatch.setattr("app.api.dependencies.get_provider", lambda _: gateway)
    resume, vacancy = setup_documents(authenticated)
    body = {
        "version_id": resume["current_version_id"],
        "vacancy_id": vacancy["id"],
        "external_processing_consent": True,
    }
    response = authenticated.post("/api/analyses", json=body)
    assert response.status_code == 202
    with environment[1]() as session:
        usage = session.scalar(select(AIUsageRow))
        assert usage.reserved == 1000 and usage.used == 0
    authenticated.put(
        "/api/vacancies/" + vacancy["id"],
        json={
            **vacancy,
            "description": vacancy["description"] + " Linux",
            "expected_revision": vacancy["row_revision"],
        },
    )
    assert authenticated.post("/api/analyses", json=body).status_code == 429
    assert process_one(environment[1], gateway)
    with environment[1]() as session:
        usage = session.scalar(select(AIUsageRow))
        assert usage.reserved == 0 and usage.used == 170
    assert authenticated.post("/api/analyses", json=body).status_code == 202


def test_renaming_hiding_and_profile_preserve_application_snapshot(authenticated):
    resume, vacancy = setup_documents(authenticated)
    application = authenticated.post(
        "/api/applications",
        json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
    ).json()
    renamed = authenticated.patch(
        "/api/resumes/" + resume["id"], json={"title": "Новое имя", "expected_revision": 1}
    )
    assert renamed.status_code == 200 and renamed.json()["revision"] == 1
    assert (
        authenticated.patch("/api/auth/me", json={"name": "Новое имя"}).json()["name"]
        == "Новое имя"
    )
    assert authenticated.delete("/api/resumes/" + resume["id"]).status_code == 204
    assert authenticated.get("/api/resumes").json() == []
    assert (
        authenticated.get("/api/applications/" + application["id"] + "/export").status_code == 200
    )
    assert authenticated.get("/api/versions/" + resume["current_version_id"]).status_code == 200


def test_application_fact_patch_creates_new_immutable_version(authenticated, environment):
    resume, vacancy = setup_documents(authenticated)
    analysis = authenticated.post(
        "/api/analyses",
        json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
    ).json()
    assert process_one(environment[1])
    with environment[1]() as session:
        row = session.get(AnalysisRow, analysis["id"])
        patch = {
            "id": "fact-test",
            "type": "fact",
            "fact_id": "fact-api",
            "fact_ids": ["fact-api"],
            "before": row.data["resume_snapshot"]["facts"][0]["description"],
            "after": "Уточнённое описание API",
            "reason": "Тест",
        }
        row.data = {**row.data, "result": {**row.data["result"], "suggestions": [patch]}}
        session.commit()
    applied = authenticated.post(
        "/api/analyses/" + analysis["id"] + "/apply",
        json={"suggestion_ids": ["fact-test"], "expected_revision": 1},
    )
    assert applied.status_code == 201, applied.text
    assert applied.json()["content"]["facts"][0]["description"] == "Уточнённое описание API"
    old = authenticated.get("/api/versions/" + resume["current_version_id"]).json()
    assert old["content"]["facts"][0]["description"] == patch["before"]


def test_migration_preserves_user_documents_and_has_reversible_schema(
    tmp_path, monkeypatch, environment
):
    from alembic.config import Config
    from sqlalchemy import text

    from alembic import command
    from app.infrastructure import database
    from app.infrastructure.database import build_engine

    if environment[1].kw["bind"].dialect.name == "postgresql":
        engine = environment[1].kw["bind"]
        database.Base.metadata.drop_all(engine)
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    else:
        engine = build_engine("sqlite:///" + str(tmp_path / "migration.db"))
    monkeypatch.setattr(database, "engine", engine)
    config = Config("alembic.ini")
    command.upgrade(config, "35a823e4c8db")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users(id,email,name,password_hash) VALUES ('owner','owner@example.com','Owner','hash')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO resumes(id,owner_id,data,created_at,updated_at,row_revision) VALUES ('resume','owner','{}','now','now',1)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO sessions(token_hash,user_id,expires_at) VALUES ('old','owner','future')"
            )
        )
    command.upgrade(config, "head")
    assert "sessions" not in inspect(engine).get_table_names()
    assert "ai_daily_usage" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM resumes")) == 1
        assert connection.scalar(text("SELECT count(*) FROM users")) == 1
    command.downgrade(config, "35a823e4c8db")
    assert "sessions" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM sessions")) == 0
        assert connection.scalar(text("SELECT count(*) FROM resumes")) == 1
    command.upgrade(config, "head")
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    engine.dispose()
