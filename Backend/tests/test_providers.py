import json
from copy import deepcopy
from dataclasses import asdict

import httpx
import pytest

from app.infrastructure.providers import TECHNOLOGIES, DeepSeekGateway, DemoProvider, mentions
from app.infrastructure.seed import DEMO_CONTENT, DEMO_VACANCIES


@pytest.mark.parametrize(
    "text,name,expected",
    [
        ("Django", "Go", False),
        ("digital", "Git", False),
        ("Go, PostgreSQL", "Go", True),
        ("golang developer", "Go", True),
        ("postgres", "PostgreSQL", True),
        ("FastAPI", "REST API", False),
    ],
)
def test_skill_boundaries(text, name, expected):
    assert mentions(text, TECHNOLOGIES[name]) == expected


def test_demo_deterministic_and_sourced():
    provider = DemoProvider()
    a = provider.analyze(DEMO_CONTENT, DEMO_VACANCIES[0])
    b = provider.analyze(DEMO_CONTENT, DEMO_VACANCIES[0])
    assert asdict(a) == asdict(b)
    descriptions = {f["description"] for f in DEMO_CONTENT["facts"]}
    for suggestion in a.suggestions:
        assert set(suggestion["after"].split("\n")).issubset(descriptions)
        assert "Kafka" not in suggestion["after"]


def test_skill_list_not_treated_as_work_experience():
    content = deepcopy(DEMO_CONTENT)
    content["skills"].append("Kafka")
    result = DemoProvider().analyze(content, DEMO_VACANCIES[0])
    kafka = next(m for m in result.matches if m.requirement == "Kafka")
    assert kafka.status == "mentioned" and not kafka.evidence


def test_deepseek_rejects_unknown_evidence_and_fabricated_quotes(monkeypatch):
    report = {
        "matches": [
            {
                "requirement": "Kafka",
                "vacancy_quote": "Kafka",
                "fact_ids": ["invented"],
                "explanation": "x",
            },
            {
                "requirement": "ML",
                "vacancy_quote": "not in vacancy",
                "fact_ids": [],
                "explanation": "x",
            },
            {
                "requirement": "Python",
                "vacancy_quote": "Python",
                "fact_ids": ["fact-api"],
                "explanation": "Есть пример",
            },
        ]
    }
    original = httpx.Client
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(report)}}],
                "usage": {"total_tokens": 250},
            },
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw)
    )
    from app.infrastructure.settings import Settings

    config = Settings(deepseek_api_key="test-key")
    result = DeepSeekGateway(config).analyze(DEMO_CONTENT, DEMO_VACANCIES[0])
    assert len(result.matches) == 1 and result.matches[0].requirement == "Python"
    prompt = json.loads(seen[0]["messages"][1]["content"])
    assert "email" not in prompt and "phone" not in prompt and "name" not in prompt
    assert seen[0]["response_format"]["type"] == "json_object"
    assert seen[0]["thinking"] == {"type": "disabled"}


def test_deepseek_summary_and_fact_patches_are_bound_to_sources(monkeypatch):
    from app.infrastructure.settings import Settings

    report = {
        "matches": [],
        "suggestions": [
            {
                "type": "fact",
                "fact_id": "fact-api",
                "fact_ids": ["fact-api"],
                "after": "Разрабатывал API на Python.",
                "reason": "Краткая формулировка",
            },
            {
                "type": "summary",
                "fact_ids": ["fact-api"],
                "after": "Backend разработчик с опытом Python.",
                "reason": "Уточнение профиля",
            },
            {
                "type": "fact",
                "fact_id": "invented",
                "fact_ids": ["fact-api"],
                "after": "Неверный фрагмент",
                "reason": "x",
            },
            {
                "type": "summary",
                "fact_ids": ["invented"],
                "after": "Неверный источник",
                "reason": "x",
            },
        ],
    }
    original = httpx.Client
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(report)}}],
                "usage": {"total_tokens": 500},
            },
        )
    )
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=transport, **kw))
    gateway = DeepSeekGateway(Settings(deepseek_api_key="test"))
    result = gateway.analyze(DEMO_CONTENT, DEMO_VACANCIES[0])
    assert len(result.suggestions) == 2
    fact = result.suggestions[0]
    assert fact["before"] == DEMO_CONTENT["facts"][0]["description"]
    assert fact["fact_id"] in fact["fact_ids"]
    assert gateway.last_usage == 500
