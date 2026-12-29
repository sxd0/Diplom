from copy import deepcopy

from app.application.common import UseCase, utcnow
from app.domain.entities import ApplicationStatus, DomainError, RevisionConflict


class ApplicationsUseCases(UseCase):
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
        expected = patch.pop("expected_revision", None)
        if expected is None or application.row_revision != expected:
            raise RevisionConflict("Карточка изменена. Обновите её перед сохранением.")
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

    def events(self, owner, app_id):
        self.require("applications", app_id, owner)
        return [r for r in self.uow.events.list(owner) if r.data["application_id"] == app_id]

    def add_event(self, owner, app_id, text):
        self.require("applications", app_id, owner)
        record = self.uow.events.add(
            owner, {"application_id": app_id, "type": "note", "text": text}
        )
        self.uow.commit()
        return record

    def export_application(self, owner, app_id):
        application = self.require("applications", app_id, owner)
        return self.exporter.export(application.data["resume_snapshot"], "pdf")
