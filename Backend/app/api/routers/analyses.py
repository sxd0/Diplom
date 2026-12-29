from fastapi import APIRouter, Depends

from app.api.dependencies import get_analyses, get_user
from app.api.presenters import output
from app.api.schemas import (
    AnalysisCreate,
    ApplySuggestions,
)

router = APIRouter()


@router.get("/analyses", tags=["analysis"])
def analyses(user=Depends(get_user), service=Depends(get_analyses)):
    return [output(r) for r in service.list_records("analyses", user.id)]


@router.post("/analyses", tags=["analysis"], status_code=202)
def analyze(body: AnalysisCreate, user=Depends(get_user), service=Depends(get_analyses)):
    return output(
        service.enqueue_analysis(
            user.id, body.version_id, body.vacancy_id, body.external_processing_consent
        )
    )


@router.get("/analyses/{analysis_id}", tags=["analysis"])
def get_analysis(analysis_id: str, user=Depends(get_user), service=Depends(get_analyses)):
    return output(service.require("analyses", analysis_id, user.id))


@router.post("/analyses/{analysis_id}/apply", tags=["analysis"], status_code=201)
def apply_analysis(
    analysis_id: str, body: ApplySuggestions, user=Depends(get_user), service=Depends(get_analyses)
):
    return output(
        service.apply_suggestions(user.id, analysis_id, body.suggestion_ids, body.expected_revision)
    )
