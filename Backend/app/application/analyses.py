from copy import deepcopy

from app.application.common import UseCase
from app.application.resumes import ResumesUseCases
from app.domain.entities import RevisionConflict
from app.domain.external_processing import require_external_permission
from app.domain.resume_changes import apply_resume_changes


class AnalysesUseCases(UseCase):
    def __init__(self, *args, resumes: ResumesUseCases, **kwargs):
        super().__init__(*args, **kwargs)
        self.resumes = resumes

    def enqueue_analysis(
        self, owner: str, version_id: str, vacancy_id: str, external_processing_consent=False
    ):
        version = self.require("versions", version_id, owner)
        vacancy = self.require("vacancies", vacancy_id, owner)
        if self.analysis_policy:
            if self.analysis_policy.requires_external_processing:
                require_external_permission(vacancy.data, external_processing_consent)
            cached, metadata = self.analysis_policy.prepare(
                owner, version, vacancy, external_processing_consent
            )
            if cached:
                return cached
        else:
            metadata = {}
        record = self.uow.analyses.add(
            owner,
            {
                **metadata,
                "status": "queued",
                "version_id": version.id,
                "vacancy_id": vacancy.id,
                "resume_snapshot": deepcopy(version.data["content"]),
                "vacancy_snapshot": deepcopy(vacancy.data),
                "result": None,
                "error": None,
            },
        )
        self.uow.commit()
        return record

    def apply_suggestions(
        self, owner: str, analysis_id: str, suggestion_ids: list[str], expected_revision: int
    ):
        analysis = self.require("analyses", analysis_id, owner)
        if analysis.data["status"] != "completed":
            raise RevisionConflict("Анализ ещё не завершён")
        source = self.require("versions", analysis.data["version_id"], owner)
        resume = self.require("resumes", source.data["resume_id"], owner)
        if resume.data["current_version_id"] != source.id:
            raise RevisionConflict("Результат относится к старой версии. Запустите новый анализ.")
        content = apply_resume_changes(
            source.data["content"], analysis.data["result"]["suggestions"], suggestion_ids
        )
        return self.resumes.revise_resume(
            owner,
            resume.id,
            content,
            "Адаптация: " + analysis.data["vacancy_snapshot"]["company"],
            expected_revision,
        )
