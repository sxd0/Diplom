"""Pure business types: no HTTP, ORM or model-provider dependencies."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class DomainError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFound(DomainError):
    pass


class RevisionConflict(DomainError):
    pass


class AuthenticationError(DomainError):
    pass


class BudgetExceeded(DomainError):
    pass


class PayloadTooLarge(DomainError):
    pass


class ApplicationStatus(StrEnum):
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    ARCHIVED = "archived"


@dataclass
class Record:
    id: str
    owner_id: str
    data: dict[str, Any]
    created_at: str
    updated_at: str
    row_revision: int = 1


@dataclass
class User:
    id: str
    email: str
    name: str
    password_hash: str
    hh_agreement_at: str | None = None
    hh_agreement_version: str | None = None


class Resume(Record):
    pass


class ResumeVersion(Record):
    pass


class Vacancy(Record):
    pass


class Analysis(Record):
    pass


class Application(Record):
    pass


class ApplicationEvent(Record):
    pass


@dataclass(frozen=True)
class Evidence:
    fact_id: str
    quote: str


@dataclass
class Match:
    requirement: str
    status: str
    explanation: str
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class AnalysisResult:
    provider: str
    matches: list[Match]
    suggestions: list[dict]
    checks: list[dict]
    summary: str
    warnings: list[str] = field(default_factory=list)


def fact_text(fact: dict) -> str:
    return " · ".join(str(fact.get(key, "")) for key in ("title", "organization", "description"))


def audit_resume(content: dict) -> list[dict]:
    """Transparent structural checks; never a hiring-probability score."""
    return [
        {"code": "name", "label": "Указано имя", "passed": bool(content.get("name", "").strip())},
        {
            "code": "role",
            "label": "Указана целевая должность",
            "passed": bool(content.get("role", "").strip()),
        },
        {
            "code": "contact",
            "label": "Есть контакт для связи",
            "passed": bool(content.get("email") or content.get("phone")),
        },
        {
            "code": "summary",
            "label": "Заполнен раздел «О себе»",
            "passed": len(content.get("summary", "").strip()) >= 30,
        },
        {
            "code": "experience",
            "label": "Есть описание опыта или проектов",
            "passed": bool(content.get("facts")),
        },
        {
            "code": "skills",
            "label": "Указаны ключевые навыки",
            "passed": bool(content.get("skills")),
        },
    ]


class ExternalServiceUnavailable(DomainError):
    pass


class ExternalRateLimit(DomainError):
    def __init__(self, message: str, retry_after: int):
        super().__init__(message)
        self.retry_after = retry_after


class IntegrationNotConfigured(DomainError):
    pass


@dataclass(frozen=True)
class VacancyPreview:
    vacancy: dict[str, str]
    source: dict[str, str]
    warnings: list[str]
