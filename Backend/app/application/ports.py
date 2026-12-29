"""Interfaces owned by the application; infrastructure implements them."""

from typing import Generic, Protocol, TypeVar

from app.domain.entities import (
    Analysis,
    AnalysisResult,
    Application,
    ApplicationEvent,
    Record,
    Resume,
    ResumeVersion,
    User,
    Vacancy,
    VacancyPreview,
)


class UnitOfWork(Protocol):
    users: "UserRepository"
    resumes: "AggregateRepository[Resume]"
    versions: "AggregateRepository[ResumeVersion]"
    vacancies: "AggregateRepository[Vacancy]"
    analyses: "AggregateRepository[Analysis]"
    applications: "AggregateRepository[Application]"
    events: "AggregateRepository[ApplicationEvent]"

    def commit(self) -> None: ...


class AnalysisProvider(Protocol):
    model: str
    prompt_version: str
    billable: bool
    last_usage: int
    request_started: bool

    def reservation(self, content: dict, vacancy: dict) -> int: ...

    def analyze(self, content: dict, vacancy: dict) -> AnalysisResult: ...


class DocumentExporter(Protocol):
    def export(self, content: dict, format: str) -> bytes: ...


T = TypeVar("T", bound=Record)


class AggregateRepository(Protocol, Generic[T]):
    def get(self, record_id: str, owner_id: str) -> T | None: ...
    def list(self, owner_id: str) -> list[T]: ...
    def add(self, owner_id: str, data: dict, record_id: str | None = None) -> T: ...
    def save(self, record: T) -> None: ...


class UserRepository(Protocol):
    def get(self, user_id: str) -> User | None: ...
    def by_email(self, email: str) -> User | None: ...
    def add(self, user: User) -> None: ...
    def save(self, user: User) -> None: ...
    def remove(self, user_id: str) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password: str, stored: str) -> bool: ...


class TokenCodec(Protocol):
    def issue(self, user_id: str) -> str: ...
    def subject(self, token: str) -> str: ...


class DocumentExtractor(Protocol):
    def __call__(self, filename: str, data: bytes) -> str: ...


class AnalysisAdmission(Protocol):
    @property
    def requires_external_processing(self) -> bool: ...

    def prepare(
        self,
        owner: str,
        version: ResumeVersion,
        vacancy: Vacancy,
        external_processing_consent: bool = False,
    ) -> tuple[Analysis | None, dict]: ...


class VacancySource(Protocol):
    def preview(self, source: str) -> "VacancyPreview": ...


class PreviewProof(Protocol):
    def issue(self, fields: dict) -> str: ...
    def verify(self, fields: dict, token: str | None) -> bool: ...
