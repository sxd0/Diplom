import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
from io import BytesIO

import httpx
from docx import Document
from sqlalchemy import select
from test_workflow import setup_documents

from app.infrastructure.database import AIGlobalUsageRow, AIUsageRow
from app.infrastructure.providers import DeepSeekGateway, StubGateway
from app.infrastructure.settings import settings
from app.infrastructure.worker import process_one


def test_stale_forms_require_revision_and_preserve_newer_values(authenticated):
    resume, vacancy = setup_documents(authenticated)
    path = "/api/vacancies/" + vacancy["id"]
    assert (
        authenticated.put(
            path, json={**vacancy, "title": "New", "expected_revision": vacancy["row_revision"]}
        ).status_code
        == 200
    )
    assert (
        authenticated.put(
            path, json={**vacancy, "title": "Old", "expected_revision": vacancy["row_revision"]}
        ).status_code
        == 409
    )
    assert authenticated.put(path, json=vacancy).status_code == 422
    app = authenticated.post(
        "/api/applications",
        json={"vacancy_id": vacancy["id"], "version_id": resume["current_version_id"]},
    ).json()
    path = "/api/applications/" + app["id"]
    assert (
        authenticated.patch(
            path,
            json={"status": "interview", "note": "New", "expected_revision": app["row_revision"]},
        ).status_code
        == 200
    )
    assert (
        authenticated.patch(
            path, json={"status": "saved", "note": "Old", "expected_revision": app["row_revision"]}
        ).status_code
        == 409
    )
    saved = authenticated.get("/api/applications").json()[0]
    assert saved["status"] == "interview" and saved["note"] == "New"


def test_docx_nested_tables_and_preview_preserve_text_order(authenticated):
    doc = Document()
    doc.add_paragraph("Иван Петров")
    table = doc.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "ivan@example.test"
    table.cell(0, 0).add_table(rows=1, cols=1).cell(0, 0).text = "Вложенный опыт"
    doc.add_paragraph("Город: Москва")
    doc.add_paragraph("Навыки")
    doc.add_paragraph("Python, SQL")
    out = BytesIO()
    doc.save(out)
    result = authenticated.post(
        "/api/documents/extract", files={"file": ("resume.docx", out.getvalue())}
    )
    assert result.status_code == 200
    payload = result.json()
    assert (
        payload["text"].index("Иван")
        < payload["text"].index("ivan@")
        < payload["text"].index("Вложенный")
        < payload["text"].index("Город")
    )
    assert payload["preview"]["email"] == "ivan@example.test"
    assert payload["preview"]["city"] == "Москва"
    assert payload["preview"]["facts"] == [] and payload["warnings"]
    assert authenticated.get("/api/resumes").json() == []


def test_duplicate_model_targets_are_filtered():
    report = {
        "matches": [],
        "suggestions": [
            {"type": "summary", "fact_ids": ["fact-api"], "after": value, "reason": "why"}
            for value in ("First", "Second")
        ],
    }
    original = httpx.Client
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(report)}}],
                "usage": {"total_tokens": 20},
            },
        )
    )
    from unittest.mock import patch

    from app.infrastructure.seed import DEMO_CONTENT, DEMO_VACANCIES
    from app.infrastructure.settings import Settings

    with patch("httpx.Client", lambda **kw: original(transport=transport, **kw)):
        result = DeepSeekGateway(Settings(deepseek_api_key="test")).analyze(
            DEMO_CONTENT, DEMO_VACANCIES[0]
        )
    assert len(result.suggestions) == 1 and result.warnings


def test_invalid_model_output_never_logged_and_connect_failure_refunds(
    authenticated, environment, monkeypatch, caplog
):
    monkeypatch.setattr(settings, "analysis_provider", "deepseek")
    monkeypatch.setattr(settings, "deepseek_api_key", "test")
    resume, vacancy = setup_documents(authenticated)
    body = {
        "version_id": resume["current_version_id"],
        "vacancy_id": vacancy["id"],
        "external_processing_consent": True,
    }
    first = authenticated.post("/api/analyses", json=body)
    assert first.status_code == 202
    original = httpx.Client

    def disconnected(request):
        raise httpx.ConnectError("no connection", request=request)

    from unittest.mock import patch

    with patch(
        "httpx.Client", lambda **kw: original(transport=httpx.MockTransport(disconnected), **kw)
    ):
        assert process_one(environment[1])
    with environment[1]() as session:
        assert session.scalar(select(AIUsageRow)).used == 0
        assert session.scalar(select(AIGlobalUsageRow)).reserved == 0
    marker = "pii@example.test"
    report = {
        "matches": [],
        "suggestions": [
            {
                "type": "summary",
                "fact_ids": ["fact-api"],
                "after": marker + "x" * 4000,
                "reason": "why",
            }
        ],
    }
    assert authenticated.post("/api/analyses", json=body).status_code == 202
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(report)}}],
                "usage": {"total_tokens": 50},
            },
        )
    )
    with patch("httpx.Client", lambda **kw: original(transport=transport, **kw)):
        assert process_one(environment[1])
    assert marker not in caplog.text and "ValidationError" in caplog.text
    with environment[1]() as session:
        assert session.scalar(select(AIUsageRow)).used == 50
        assert session.scalar(select(AIGlobalUsageRow)).used == 50


def test_offset_dates_sorted_by_instant(authenticated):
    resume, vacancy = setup_documents(authenticated)
    app = authenticated.post(
        "/api/applications",
        json={"vacancy_id": vacancy["id"], "version_id": resume["current_version_id"]},
    ).json()
    past = (
        (datetime.now(UTC) - timedelta(minutes=30))
        .astimezone(timezone(timedelta(hours=3)))
        .isoformat()
    )
    assert (
        authenticated.patch(
            "/api/applications/" + app["id"],
            json={"next_action_at": past, "expected_revision": app["row_revision"]},
        ).status_code
        == 200
    )
    assert authenticated.get("/api/dashboard").json()["upcoming"] == []


def test_global_budget_and_consent_cannot_be_bypassed_by_new_owner(
    authenticated, environment, monkeypatch
):
    class Paid(StubGateway):
        billable = True

        def reservation(self, *_):
            return 1000

    monkeypatch.setattr(settings, "deepseek_api_key", "test")
    monkeypatch.setattr(settings, "ai_global_daily_token_limit", 1500)
    monkeypatch.setattr("app.api.dependencies.get_provider", lambda _: Paid())
    resume, vacancy = setup_documents(authenticated)
    body = {"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]}
    assert authenticated.post("/api/analyses", json=body).status_code == 400
    assert (
        authenticated.post(
            "/api/analyses", json={**body, "external_processing_consent": True}
        ).status_code
        == 202
    )
    from fastapi.testclient import TestClient

    with TestClient(environment[0]) as other:
        assert (
            other.post(
                "/api/auth/register",
                json={
                    "name": "Other",
                    "email": "other@example.test",
                    "password": "PasswordStrong42!",
                },
            ).status_code
            == 201
        )
        second, job = setup_documents(other)
        assert (
            other.post(
                "/api/analyses",
                json={
                    "version_id": second["current_version_id"],
                    "vacancy_id": job["id"],
                    "external_processing_consent": True,
                },
            ).status_code
            == 429
        )


def test_hh_url_cannot_be_sent_to_external_model(authenticated, monkeypatch):
    class Paid(StubGateway):
        billable = True

    monkeypatch.setattr("app.api.dependencies.get_provider", lambda _: Paid())
    resume, vacancy = setup_documents(authenticated)
    assert (
        authenticated.put(
            "/api/vacancies/" + vacancy["id"],
            json={
                **vacancy,
                "url": "https://hh.ru/vacancy/123",
                "expected_revision": vacancy["row_revision"],
            },
        ).status_code
        == 200
    )
    response = authenticated.post(
        "/api/analyses",
        json={
            "version_id": resume["current_version_id"],
            "vacancy_id": vacancy["id"],
            "external_processing_consent": True,
        },
    )
    assert response.status_code == 400 and "hh.ru" in response.json()["detail"]


def test_auth_registration_rate_limit_returns_retry_after(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_register_limit", 1)
    body = {"name": "One", "email": "rate-one@example.test", "password": "StrongPassword42!"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    response = client.post("/api/auth/register", json={**body, "email": "rate-two@example.test"})
    assert response.status_code == 429 and int(response.headers["Retry-After"]) > 0


def test_domain_rejects_multiple_summary_targets_even_with_irrelevant_fact_ids():
    import pytest

    from app.domain.entities import DomainError
    from app.domain.resume_changes import apply_resume_changes

    source = {"summary": "Before", "facts": [{"id": "a", "description": "Original"}]}
    proposals = [
        {
            "id": str(i),
            "type": "summary",
            "fact_id": fid,
            "fact_ids": ["a"],
            "before": "Before",
            "after": "After",
        }
        for i, fid in enumerate((None, "a"))
    ]
    with pytest.raises(DomainError):
        apply_resume_changes(source, proposals, ["0", "1"])
    assert source["summary"] == "Before"


def test_application_exports_archived_resume_after_both_source_documents_change(authenticated):
    from pypdf import PdfReader

    from app.infrastructure.seed import DEMO_CONTENT, DEMO_VACANCIES

    original = {**deepcopy(DEMO_CONTENT), "summary": "ARCHIVE_OLD_UNIQUE_SUMMARY"}
    resume = authenticated.post(
        "/api/resumes", json={"title": "Archive", "content": original}
    ).json()
    vacancy = authenticated.post("/api/vacancies", json=DEMO_VACANCIES[0]).json()
    application = authenticated.post(
        "/api/applications",
        json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
    ).json()
    assert (
        authenticated.post(
            "/api/resumes/" + resume["id"] + "/versions",
            json={
                "content": {**original, "summary": "CURRENT_NEW_UNIQUE_SUMMARY"},
                "expected_revision": 1,
            },
        ).status_code
        == 201
    )
    assert (
        authenticated.put(
            "/api/vacancies/" + vacancy["id"],
            json={
                **vacancy,
                "title": "New unrelated vacancy title",
                "expected_revision": vacancy["row_revision"],
            },
        ).status_code
        == 200
    )
    stored = authenticated.get("/api/applications").json()[0]
    assert stored["resume_snapshot"] == application["resume_snapshot"]
    assert stored["vacancy_snapshot"] == application["vacancy_snapshot"]
    exported = authenticated.get("/api/applications/" + application["id"] + "/export")
    assert exported.status_code == 200
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(exported.content)).pages)
    assert "ARCHIVE_OLD_UNIQUE_SUMMARY" in text
    assert "CURRENT_NEW_UNIQUE_SUMMARY" not in text
