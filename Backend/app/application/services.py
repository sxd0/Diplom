"""Use cases. All reads are scoped to the authenticated owner."""

from copy import deepcopy
from datetime import UTC, datetime

from app.application.ports import AnalysisAdmission, DocumentExporter, DocumentExtractor, UnitOfWork
from app.domain.entities import ApplicationStatus, DomainError, NotFound, RevisionConflict


def utcnow() -> str:
    return datetime.now(UTC).isoformat()


class CareerService:
    def __init__(
        self,
        uow: UnitOfWork,
        exporter: DocumentExporter | None = None,
        extractor: DocumentExtractor | None = None,
        analysis_policy: AnalysisAdmission | None = None,
    ):
        self.uow = uow
        self.exporter = exporter
        self.extractor = extractor
        self.analysis_policy = analysis_policy

    def require(self, kind: str, record_id: str, owner: str):
        record = getattr(self.uow, kind).get(record_id, owner)
        if record is None or (kind == "resumes" and record.data.get("deleted_at")):
            raise NotFound("Запись не найдена")
        return record

    def create_resume(self, owner: str, title: str, content: dict):
        resume = self.uow.resumes.add(owner, {"title": title, "revision": 1})
        version = self.uow.versions.add(
            owner,
            {
                "resume_id": resume.id,
                "revision": 1,
                "label": "Исходная версия",
                "content": deepcopy(content),
                "parent_id": None,
            },
        )
        resume.data["current_version_id"] = version.id
        self.uow.resumes.save(resume)
        self.uow.commit()
        return resume

    def revise_resume(
        self, owner: str, resume_id: str, content: dict, label: str, expected_revision: int
    ):
        resume = self.require("resumes", resume_id, owner)
        if resume.data["revision"] != expected_revision:
            raise RevisionConflict("Резюме уже изменилось. Обновите страницу перед сохранением.")
        revision = expected_revision + 1
        version = self.uow.versions.add(
            owner,
            {
                "resume_id": resume_id,
                "revision": revision,
                "label": label,
                "content": deepcopy(content),
                "parent_id": resume.data["current_version_id"],
            },
        )
        resume.data.update(revision=revision, current_version_id=version.id)
        self.uow.resumes.save(resume)
        self.uow.commit()
        return version

    def enqueue_analysis(self, owner: str, version_id: str, vacancy_id: str):
        version = self.require("versions", version_id, owner)
        vacancy = self.require("vacancies", vacancy_id, owner)
        if self.analysis_policy:
            cached, metadata = self.analysis_policy.prepare(owner, version, vacancy)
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
        content = deepcopy(source.data["content"])
        available = {s["id"]: s for s in analysis.data["result"]["suggestions"]}
        if not suggestion_ids or any(s not in available for s in suggestion_ids):
            raise DomainError("Выберите существующие предложения")
        for sid in dict.fromkeys(suggestion_ids):
            s = available[sid]
            facts = {f["id"] for f in content.get("facts", [])}
            if not s.get("fact_ids") or any(fid not in facts for fid in s["fact_ids"]):
                raise DomainError("Предложение не содержит корректных ссылок на опыт")
            if s["type"] == "summary":
                if content.get("summary", "") != s["before"]:
                    raise RevisionConflict("Исходный раздел изменён")
                content["summary"] = s["after"]
            elif s["type"] == "fact":
                fact = next((f for f in content["facts"] if f["id"] == s["fact_id"]), None)
                if not fact or fact["description"] != s["before"]:
                    raise RevisionConflict("Исходный фрагмент изменён")
                fact["description"] = s["after"]
            else:
                raise DomainError("Неизвестный тип предложения")
        return self.revise_resume(
            owner,
            resume.id,
            content,
            "Адаптация: " + analysis.data["vacancy_snapshot"]["company"],
            expected_revision,
        )

    def create_application(self, owner: str, vacancy_id: str, version_id: str, note: str):
        vacancy = self.require("vacancies", vacancy_id, owner)
        version = self.require("versions", version_id, owner)
        application = self.uow.applications.add(
            owner,
            {
                "vacancy_id": vacancy_id,
                "version_id": version_id,
                "vacancy_snapshot": deepcopy(vacancy.data),
                "resume_snapshot": deepcopy(version.data["content"]),
                "status": ApplicationStatus.SAVED.value,
                "note": note,
                "next_action_at": None,
                "applied_at": None,
            },
        )
        self.uow.events.add(
            owner,
            {"application_id": application.id, "type": "created", "text": "Карточка создана"},
        )
        self.uow.commit()
        return application

    def update_application(self, owner: str, app_id: str, patch: dict):
        application = self.require("applications", app_id, owner)
        if patch.get("note", "ok") is None:
            raise DomainError("Заметка не может быть null")
        new_status = patch.get("status", application.data["status"])
        if new_status not in {s.value for s in ApplicationStatus}:
            raise DomainError("Неизвестный статус")
        if new_status != application.data["status"]:
            self.uow.events.add(
                owner,
                {
                    "application_id": app_id,
                    "type": "status",
                    "text": f"{application.data['status']} → {new_status}",
                },
            )
            if new_status == "applied" and not application.data["applied_at"]:
                application.data["applied_at"] = utcnow()
        application.data.update(patch)
        self.uow.applications.save(application)
        self.uow.commit()
        return application

    def list_records(self, kind, owner):
        return [r for r in getattr(self.uow, kind).list(owner) if not r.data.get("deleted_at")]

    def save_vacancy(self, owner, data, vacancy_id=None):
        if vacancy_id:
            record = self.require("vacancies", vacancy_id, owner)
            record.data = data
            self.uow.vacancies.save(record)
        else:
            record = self.uow.vacancies.add(owner, data)
        self.uow.commit()
        return record

    def rename_resume(self, owner, resume_id, title, expected_revision=None):
        record = self.require("resumes", resume_id, owner)
        if expected_revision is not None and record.data["revision"] != expected_revision:
            raise RevisionConflict("Резюме уже изменилось")
        record.data["title"] = title.strip()
        self.uow.resumes.save(record)
        self.uow.commit()
        return record

    def delete_resume(self, owner, resume_id):
        record = self.require("resumes", resume_id, owner)
        record.data["deleted_at"] = utcnow()
        self.uow.resumes.save(record)
        self.uow.commit()

    def add_event(self, owner, app_id, text):
        self.require("applications", app_id, owner)
        record = self.uow.events.add(
            owner, {"application_id": app_id, "type": "note", "text": text}
        )
        self.uow.commit()
        return record

    def events(self, owner, app_id):
        self.require("applications", app_id, owner)
        return [r for r in self.uow.events.list(owner) if r.data["application_id"] == app_id]

    def export_version(self, owner, version_id, format):
        if format not in {"pdf", "docx"}:
            raise DomainError("Поддерживается экспорт PDF и DOCX")
        version = self.require("versions", version_id, owner)
        return self.exporter.export(version.data["content"], format), version.data["revision"]

    def export_application(self, owner, app_id):
        application = self.require("applications", app_id, owner)
        return self.exporter.export(application.data["resume_snapshot"], "pdf")

    def import_document(self, filename, data):
        from app.domain.entities import PayloadTooLarge

        if len(data) > 5_000_000:
            raise PayloadTooLarge("Максимальный размер файла — 5 МБ")
        try:
            text = self.extractor(filename, data)
        except Exception as exc:
            raise DomainError(
                "Не удалось прочитать документ. Используйте текстовый PDF, DOCX или TXT."
            ) from exc
        if not text.strip():
            raise DomainError("В документе нет текстового слоя. Вставьте текст вручную.")
        return {"text": text, "note": "Проверьте извлечённый текст и заполните разделы резюме."}

    def dashboard(self, owner):
        applications = self.uow.applications.list(owner)
        now = datetime.now(UTC)
        upcoming = [
            a
            for a in applications
            if a.data.get("next_action_at")
            and datetime.fromisoformat(a.data["next_action_at"]).replace(tzinfo=UTC) >= now
        ]
        return {
            "counts": {
                s.value: sum(a.data["status"] == s.value for a in applications)
                for s in ApplicationStatus
            },
            "total": len(applications),
            "resumes": len(self.list_records("resumes", owner)),
            "vacancies": len(self.uow.vacancies.list(owner)),
            "upcoming": sorted(upcoming, key=lambda a: a.data["next_action_at"])[:5],
        }

    def export_account(self, owner):
        return {
            kind: getattr(self.uow, kind).list(owner)
            for kind in ("resumes", "versions", "vacancies", "analyses", "applications", "events")
        }

    def resume_details(self, owner, resume_id):
        resume = self.require("resumes", resume_id, owner)
        versions = [v for v in self.uow.versions.list(owner) if v.data["resume_id"] == resume_id]
        current = self.require("versions", resume.data["current_version_id"], owner)
        return resume, versions, current
