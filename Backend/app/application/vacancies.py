from copy import deepcopy

from app.application.common import UseCase
from app.domain.entities import DomainError, RevisionConflict


class VacanciesUseCases(UseCase):
    def save_vacancy(self, owner, data, vacancy_id=None, expected_revision=None):
        data = deepcopy(data)
        proof = data.pop("preview_token", None)
        if vacancy_id:
            record = self.require("vacancies", vacancy_id, owner)
            if expected_revision is None or record.row_revision != expected_revision:
                raise RevisionConflict("Вакансия изменена. Обновите её перед сохранением.")
            if record.data.get("source") == "hh_api":
                data["source"] = "hh_api"
                if data != record.data:
                    raise DomainError(
                        "Содержание вакансии hh.ru доступно только для чтения. Заметки добавляйте в отклике."
                    )
            record.data = data
            self.uow.vacancies.save(record)
        else:
            if data.get("source") == "hh_api" and (
                not self.vacancy_proof
                or not self.vacancy_proof.verify({**data, "owner_id": owner}, proof)
            ):
                raise DomainError(
                    "Обновите предварительный просмотр hh.ru и сохраните поля без изменений"
                )
            record = self.uow.vacancies.add(owner, data)
        self.uow.commit()
        return record

    def preview_hh(self, owner, source):
        result = self.vacancy_source.preview(source)
        return {
            "vacancy": result.vacancy,
            "source": result.source,
            "warnings": result.warnings,
            "preview_token": self.vacancy_proof.issue({**result.vacancy, "owner_id": owner}),
        }
