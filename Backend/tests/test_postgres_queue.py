"""Concurrency checks run only against the explicitly selected disposable test DB."""

from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import pytest
from sqlalchemy import func, select
from test_workflow import setup_documents

from app.application.services import CareerService
from app.domain.entities import BudgetExceeded
from app.infrastructure.analysis_budget import SQLAnalysisPolicy
from app.infrastructure.database import AIUsageRow, AnalysisRow, SQLUnitOfWork
from app.infrastructure.providers import StubGateway
from app.infrastructure.settings import settings
from app.infrastructure.worker import process_one


class PaidGateway(StubGateway):
    billable = True
    model = "concurrency-test"
    last_usage = 100

    def reservation(self, *_):
        return 1000


def require_postgres(environment):
    if environment[1].kw["bind"].dialect.name != "postgresql":
        pytest.skip("Requires TEST_DATABASE_URL pointing to disposable PostgreSQL *_test database")


def test_parallel_admission_deduplicates_atomically(authenticated, environment, monkeypatch):
    require_postgres(environment)
    monkeypatch.setattr(settings, "deepseek_api_key", "test-only")
    resume, vacancy = setup_documents(authenticated)
    owner = authenticated.get("/api/auth/me").json()["id"]

    def enqueue(_):
        with environment[1]() as session:
            service = CareerService(
                SQLUnitOfWork(session),
                analysis_policy=SQLAnalysisPolicy(session, PaidGateway(), settings),
            )
            return service.enqueue_analysis(
                owner, resume["current_version_id"], vacancy["id"], True
            ).id

    with ThreadPoolExecutor(max_workers=2) as executor:
        ids = list(executor.map(enqueue, range(2)))
    assert ids[0] == ids[1]
    with environment[1]() as session:
        assert session.scalar(select(func.count()).select_from(AnalysisRow)) == 1
        assert session.scalar(select(AIUsageRow)).reserved == 1000


def test_parallel_budget_never_admits_more_than_limit(authenticated, environment, monkeypatch):
    require_postgres(environment)
    monkeypatch.setattr(settings, "deepseek_api_key", "test-only")
    monkeypatch.setattr(settings, "ai_daily_token_limit", 1200)
    resume, vacancy = setup_documents(authenticated)
    second = authenticated.post(
        "/api/vacancies", json={**vacancy, "description": vacancy["description"] + " Linux"}
    ).json()
    owner = authenticated.get("/api/auth/me").json()["id"]

    def enqueue(vacancy_id):
        with environment[1]() as session:
            service = CareerService(
                SQLUnitOfWork(session),
                analysis_policy=SQLAnalysisPolicy(session, PaidGateway(), settings),
            )
            try:
                service.enqueue_analysis(owner, resume["current_version_id"], vacancy_id, True)
                return "accepted"
            except BudgetExceeded:
                return "limited"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(enqueue, [vacancy["id"], second["id"]]))
    assert sorted(outcomes) == ["accepted", "limited"]
    with environment[1]() as session:
        usage = session.scalar(select(AIUsageRow))
        assert usage.reserved == 1000 and usage.used == 0


def test_parallel_workers_claim_each_job_once(authenticated, environment):
    require_postgres(environment)
    resume, vacancy = setup_documents(authenticated)
    second = authenticated.post(
        "/api/vacancies", json={**vacancy, "description": vacancy["description"] + " Linux"}
    ).json()
    for item in (vacancy, second):
        assert (
            authenticated.post(
                "/api/analyses",
                json={"version_id": resume["current_version_id"], "vacancy_id": item["id"]},
            ).status_code
            == 202
        )

    class CountingGateway(StubGateway):
        count = 0
        lock = Lock()

        def analyze(self, *args):
            with self.lock:
                self.count += 1
            return super().analyze(*args)

    gateway = CountingGateway()
    with ThreadPoolExecutor(max_workers=3) as executor:
        outcomes = list(executor.map(lambda _: process_one(environment[1], gateway), range(3)))
    assert outcomes.count(True) == 2 and gateway.count == 2
    with environment[1]() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(AnalysisRow)
                .where(AnalysisRow.status == "completed")
            )
            == 2
        )


def test_global_budget_serializes_admission_across_owners(authenticated, environment, monkeypatch):
    require_postgres(environment)
    monkeypatch.setattr(settings, "deepseek_api_key", "test-only")
    monkeypatch.setattr(settings, "ai_global_daily_token_limit", 1500)
    first, vacancy = setup_documents(authenticated)
    first_owner = authenticated.get("/api/auth/me").json()["id"]
    from fastapi.testclient import TestClient

    with TestClient(environment[0]) as other:
        other.post(
            "/api/auth/register",
            json={"name": "Other", "email": "global@example.test", "password": "StrongPassword42!"},
        )
        second, other_vacancy = setup_documents(other)
        second_owner = other.get("/api/auth/me").json()["id"]

    def enqueue(args):
        owner, version_id, vacancy_id = args
        with environment[1]() as session:
            service = CareerService(
                SQLUnitOfWork(session),
                analysis_policy=SQLAnalysisPolicy(session, PaidGateway(), settings),
            )
            try:
                service.enqueue_analysis(owner, version_id, vacancy_id, True)
                return "accepted"
            except BudgetExceeded:
                return "limited"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                enqueue,
                [
                    (first_owner, first["current_version_id"], vacancy["id"]),
                    (second_owner, second["current_version_id"], other_vacancy["id"]),
                ],
            )
        )
    assert sorted(results) == ["accepted", "limited"]
    from app.infrastructure.database import AIGlobalUsageRow

    with environment[1]() as session:
        assert session.scalar(select(AIGlobalUsageRow)).reserved == 1000
