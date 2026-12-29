from copy import deepcopy

from app.application.common import UseCase, utcnow
from app.domain.entities import DomainError, RevisionConflict


class ResumesUseCases(UseCase):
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

    def resume_details(self, owner, resume_id):
        resume = self.require("resumes", resume_id, owner)
        versions = [v for v in self.uow.versions.list(owner) if v.data["resume_id"] == resume_id]
        current = self.require("versions", resume.data["current_version_id"], owner)
        return resume, versions, current

    def export_version(self, owner, version_id, format):
        if format not in {"pdf", "docx"}:
            raise DomainError("Поддерживается экспорт PDF и DOCX")
        version = self.require("versions", version_id, owner)
        return self.exporter.export(version.data["content"], format), version.data["revision"]
