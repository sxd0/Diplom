from copy import deepcopy

import httpx
import pytest

from app.domain.entities import (
    DomainError,
    ExternalRateLimit,
    ExternalServiceUnavailable,
    IntegrationNotConfigured,
)
from app.infrastructure.hh import HHVacancySource, vacancy_id
from app.infrastructure.settings import Settings, settings


@pytest.mark.parametrize(
    "source",
    [
        "123",
        "https://hh.ru/vacancy/123",
        "https://spb.hh.ru/vacancy/123?from=search",
        "https://api.hh.ru/vacancies/123",
    ],
)
def test_hh_only_extracts_numeric_id(source):
    assert vacancy_id(source) == "123"


@pytest.mark.parametrize(
    "source",
    [
        "http://hh.ru/vacancy/123",
        "https://hh.ru.evil.test/vacancy/123",
        "https://evil.test/?url=https://hh.ru/vacancy/123",
        "https://hh.ru@127.0.0.1/vacancy/123",
        "https://hh.ru:8080/vacancy/123",
        "https://127.0.0.1/vacancy/123",
        "https://hh.ru/vacancy/../123",
        "https://hh.ru/vacancy/１２３",
    ],
)
def test_hh_rejects_unsafe_destination(source):
    with pytest.raises(DomainError):
        vacancy_id(source)


def config():
    return Settings(
        hh_enabled=True, hh_app_registered=True, hh_user_agent="Test/1.0 (test@example.test)"
    )


def test_hh_disabled_never_calls_network():
    calls = []
    gateway = HHVacancySource(
        Settings(), httpx.MockTransport(lambda request: calls.append(request))
    )
    with pytest.raises(IntegrationNotConfigured):
        gateway.preview("123")
    assert calls == []


def test_hh_fixed_origin_html_cache_and_no_redirects():
    calls = []

    def handler(request):
        calls.append(request)
        assert str(request.url) == "https://api.hh.ru/vacancies/123"
        assert request.headers["HH-User-Agent"] == "Test/1.0 (test@example.test)"
        return httpx.Response(
            200,
            json={
                "name": "Developer",
                "description": "<p>Python &amp; SQL</p><ul><li>API development</li></ul>",
                "employer": {"name": "Company"},
                "area": {"name": "Москва"},
                "salary": {"from": 100, "to": 200, "currency": "RUR", "gross": False},
            },
        )

    gateway = HHVacancySource(config(), httpx.MockTransport(handler))
    preview = gateway.preview("https://spb.hh.ru/vacancy/123")
    assert preview.vacancy["description"] == "Python & SQL\nAPI development"
    assert preview.vacancy["source"] == "hh_api"
    gateway.preview("123")
    assert len(calls) == 1
    redirected = HHVacancySource(
        config(),
        httpx.MockTransport(
            lambda request: httpx.Response(302, headers={"Location": "http://127.0.0.1/secret"})
        ),
    )
    with pytest.raises(ExternalServiceUnavailable):
        redirected.preview("123")


def test_hh_retry_after_cooldown_no_automatic_retry():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": "999999"})

    gateway = HHVacancySource(config(), httpx.MockTransport(handler))
    with pytest.raises(ExternalRateLimit) as error:
        gateway.preview("123")
    assert error.value.retry_after == 3600
    with pytest.raises(ExternalRateLimit):
        gateway.preview("456")
    assert len(calls) == 1


def test_hh_preview_agreement_and_immutable_save(authenticated, monkeypatch):
    monkeypatch.setattr(settings, "hh_enabled", True)
    monkeypatch.setattr(settings, "hh_app_registered", True)
    monkeypatch.setattr(settings, "hh_user_agent", "Test/1.0 (test@example.test)")
    gateway = HHVacancySource(
        settings,
        httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "name": "Developer",
                    "description": "<p>Python backend development</p>",
                    "employer": {"name": "Company"},
                },
            )
        ),
    )
    monkeypatch.setattr("app.api.dependencies.hh_source", gateway)
    assert (
        authenticated.post("/api/vacancies/import/hh-preview", json={"source": "123"}).status_code
        == 400
    )
    accepted = authenticated.post("/api/auth/hh-agreement", json={"accepted": True})
    assert accepted.status_code == 200 and accepted.json()["hh_agreement_accepted"]
    preview = authenticated.post("/api/vacancies/import/hh-preview", json={"source": "123"}).json()
    assert authenticated.get("/api/vacancies").json() == []
    altered = deepcopy(preview["vacancy"])
    altered["title"] = "Altered"
    assert (
        authenticated.post(
            "/api/vacancies", json={**altered, "preview_token": preview["preview_token"]}
        ).status_code
        == 400
    )
    saved = authenticated.post(
        "/api/vacancies", json={**preview["vacancy"], "preview_token": preview["preview_token"]}
    )
    assert saved.status_code == 201, saved.text
    row = saved.json()
    assert (
        authenticated.put(
            "/api/vacancies/" + row["id"],
            json={
                **row,
                "source": "manual",
                "title": "Altered",
                "expected_revision": row["row_revision"],
            },
        ).status_code
        == 400
    )
    assert (
        authenticated.post(
            "/api/auth/register",
            json={
                "name": "No agreement",
                "email": "no@example.test",
                "password": "PasswordStrong42!",
            },
        ).status_code
        == 400
    )


def test_hh_archived_source_is_rejected_without_save():
    gateway = HHVacancySource(
        config(),
        httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "archived": True,
                    "name": "Old",
                    "description": "Old public vacancy description",
                    "employer": {"name": "Old Company"},
                },
            )
        ),
    )
    with pytest.raises(ExternalServiceUnavailable):
        gateway.preview("123")
