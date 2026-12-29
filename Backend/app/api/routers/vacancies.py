from fastapi import APIRouter, Depends

from app.api.dependencies import get_accounts, get_user, get_vacancies
from app.api.presenters import output
from app.api.schemas import (
    HHPreviewInput,
    VacancyInput,
    VacancyUpdate,
)

router = APIRouter()


@router.get("/vacancies", tags=["vacancies"])
def vacancies(user=Depends(get_user), service=Depends(get_vacancies)):
    return [output(r) for r in service.list_records("vacancies", user.id)]


@router.post("/vacancies", tags=["vacancies"], status_code=201)
def create_vacancy(
    body: VacancyInput,
    user=Depends(get_user),
    service=Depends(get_vacancies),
    accounts=Depends(get_accounts),
):
    if body.source == "hh_api":
        accounts.require_hh_agreement(user)
    return output(service.save_vacancy(user.id, body.model_dump()))


@router.put("/vacancies/{vacancy_id}", tags=["vacancies"])
def update_vacancy(
    vacancy_id: str, body: VacancyUpdate, user=Depends(get_user), service=Depends(get_vacancies)
):
    return output(
        service.save_vacancy(
            user.id,
            body.model_dump(exclude={"expected_revision"}),
            vacancy_id,
            body.expected_revision,
        )
    )


@router.post("/vacancies/import/hh-preview", tags=["vacancies"])
def hh_preview(
    body: HHPreviewInput,
    user=Depends(get_user),
    accounts=Depends(get_accounts),
    service=Depends(get_vacancies),
):
    accounts.require_hh_agreement(user)
    return service.preview_hh(user.id, body.source)
