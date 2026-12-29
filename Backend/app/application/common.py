from datetime import UTC, datetime

from app.application.ports import (
    AnalysisAdmission,
    DocumentExporter,
    DocumentExtractor,
    PreviewProof,
    UnitOfWork,
    VacancySource,
)
from app.domain.entities import NotFound


def as_utc(value: str):
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def utcnow() -> str:
    return datetime.now(UTC).isoformat()


class UseCase:
    def __init__(
        self,
        uow: UnitOfWork,
        exporter: DocumentExporter | None = None,
        extractor: DocumentExtractor | None = None,
        analysis_policy: AnalysisAdmission | None = None,
        vacancy_source: VacancySource | None = None,
        vacancy_proof: PreviewProof | None = None,
    ):
        self.uow = uow
        self.exporter = exporter
        self.extractor = extractor
        self.analysis_policy = analysis_policy
        self.vacancy_source, self.vacancy_proof = vacancy_source, vacancy_proof

    def require(self, kind: str, record_id: str, owner: str):
        record = getattr(self.uow, kind).get(record_id, owner)
        if record is None or (kind == "resumes" and record.data.get("deleted_at")):
            raise NotFound("Запись не найдена")
        return record

    def list_records(self, kind, owner):
        return [r for r in getattr(self.uow, kind).list(owner) if not r.data.get("deleted_at")]
