import json

from fastapi import APIRouter, Depends, File, Response, UploadFile

from app.api.dependencies import check_database, get_accounts, get_service, get_user
from app.api.schemas import (
    AnalysisCreate,
    ApplicationCreate,
    ApplicationUpdate,
    ApplySuggestions,
    Credentials,
    EventCreate,
    ProfileUpdate,
    Registration,
    ResumeCreate,
    ResumeRename,
    ResumeUpdate,
    VacancyInput,
)
from app.infrastructure.settings import settings

router = APIRouter(prefix="/api")


def output(record):
    return {
        "id": record.id,
        **record.data,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


def public_user(user):
    return {"id": user.id, "name": user.name, "email": user.email}


def set_cookie(response, token):
    response.set_cookie(
        "career_access",
        token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.jwt_ttl_minutes * 60,
        path="/",
    )


@router.get("/health", tags=["system"])
def health(_=Depends(check_database)):
    return {"status": "ok"}


@router.get("/meta", tags=["system"])
def meta():
    return {
        "name": "CareerFlow",
        "version": "1.0.0",
        "analysis_provider": settings.analysis_provider,
        "model": settings.deepseek_model if settings.analysis_provider == "deepseek" else None,
        "demo_available": settings.seed_demo,
    }


@router.post("/auth/register", tags=["auth"], status_code=201)
def register(body: Registration, response: Response, accounts=Depends(get_accounts)):
    user, token = accounts.register(body.email, body.name, body.password)
    set_cookie(response, token)
    return public_user(user)


@router.post("/auth/login", tags=["auth"])
def login(body: Credentials, response: Response, accounts=Depends(get_accounts)):
    user, token = accounts.login(body.email, body.password)
    set_cookie(response, token)
    return public_user(user)


@router.post("/auth/logout", tags=["auth"], status_code=204)
def logout(response: Response):
    response.delete_cookie("career_access", path="/")


@router.get("/auth/me", tags=["auth"])
def me(user=Depends(get_user)):
    return public_user(user)


@router.get("/resumes", tags=["resumes"])
def resumes(user=Depends(get_user), service=Depends(get_service)):
    return [output(r) for r in service.list_records("resumes", user.id)]


@router.post("/resumes", tags=["resumes"], status_code=201)
def create_resume(body: ResumeCreate, user=Depends(get_user), service=Depends(get_service)):
    return output(service.create_resume(user.id, body.title, body.content.model_dump()))


@router.get("/resumes/{resume_id}", tags=["resumes"])
def get_resume(resume_id: str, user=Depends(get_user), service=Depends(get_service)):
    resume, versions, current = service.resume_details(user.id, resume_id)
    return {**output(resume), "versions": [output(v) for v in versions], "current": output(current)}


@router.post("/resumes/{resume_id}/versions", tags=["resumes"], status_code=201)
def revise_resume(
    resume_id: str, body: ResumeUpdate, user=Depends(get_user), service=Depends(get_service)
):
    return output(
        service.revise_resume(
            user.id, resume_id, body.content.model_dump(), body.label, body.expected_revision
        )
    )


@router.get("/versions/{version_id}", tags=["resumes"])
def get_version(version_id: str, user=Depends(get_user), service=Depends(get_service)):
    return output(service.require("versions", version_id, user.id))


@router.get("/versions/{version_id}/export", tags=["resumes"])
def export_version(
    version_id: str, format: str = "pdf", user=Depends(get_user), service=Depends(get_service)
):
    document, revision = service.export_version(user.id, version_id, format)
    media = (
        "application/pdf"
        if format == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return Response(
        document,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="resume-v{revision}.{format}"'},
    )


@router.post("/documents/extract", tags=["resumes"])
async def import_document(
    file: UploadFile = File(...), user=Depends(get_user), service=Depends(get_service)
):
    data = await file.read(5_000_001)
    return service.import_document(file.filename or "", data)


@router.get("/vacancies", tags=["vacancies"])
def vacancies(user=Depends(get_user), service=Depends(get_service)):
    return [output(r) for r in service.list_records("vacancies", user.id)]


@router.post("/vacancies", tags=["vacancies"], status_code=201)
def create_vacancy(body: VacancyInput, user=Depends(get_user), service=Depends(get_service)):
    return output(service.save_vacancy(user.id, body.model_dump()))


@router.put("/vacancies/{vacancy_id}", tags=["vacancies"])
def update_vacancy(
    vacancy_id: str, body: VacancyInput, user=Depends(get_user), service=Depends(get_service)
):
    return output(service.save_vacancy(user.id, body.model_dump(), vacancy_id))


@router.get("/analyses", tags=["analysis"])
def analyses(user=Depends(get_user), service=Depends(get_service)):
    return [output(r) for r in service.list_records("analyses", user.id)]


@router.post("/analyses", tags=["analysis"], status_code=202)
def analyze(body: AnalysisCreate, user=Depends(get_user), service=Depends(get_service)):
    return output(service.enqueue_analysis(user.id, body.version_id, body.vacancy_id))


@router.get("/analyses/{analysis_id}", tags=["analysis"])
def get_analysis(analysis_id: str, user=Depends(get_user), service=Depends(get_service)):
    return output(service.require("analyses", analysis_id, user.id))


@router.post("/analyses/{analysis_id}/apply", tags=["analysis"], status_code=201)
def apply_analysis(
    analysis_id: str, body: ApplySuggestions, user=Depends(get_user), service=Depends(get_service)
):
    return output(
        service.apply_suggestions(user.id, analysis_id, body.suggestion_ids, body.expected_revision)
    )


@router.get("/applications", tags=["applications"])
def applications(user=Depends(get_user), service=Depends(get_service)):
    return [output(r) for r in service.list_records("applications", user.id)]


@router.post("/applications", tags=["applications"], status_code=201)
def create_application(
    body: ApplicationCreate, user=Depends(get_user), service=Depends(get_service)
):
    return output(service.create_application(user.id, body.vacancy_id, body.version_id, body.note))


@router.patch("/applications/{app_id}", tags=["applications"])
def patch_application(
    app_id: str, body: ApplicationUpdate, user=Depends(get_user), service=Depends(get_service)
):
    patch = body.model_dump(mode="json", exclude_unset=True)
    return output(service.update_application(user.id, app_id, patch))


@router.get("/applications/{app_id}/events", tags=["applications"])
def events(app_id: str, user=Depends(get_user), service=Depends(get_service)):
    return [output(r) for r in service.events(user.id, app_id)]


@router.post("/applications/{app_id}/events", tags=["applications"], status_code=201)
def add_event(app_id: str, body: EventCreate, user=Depends(get_user), service=Depends(get_service)):
    return output(service.add_event(user.id, app_id, body.text))


@router.get("/applications/{app_id}/export", tags=["applications"])
def export_snapshot(app_id: str, user=Depends(get_user), service=Depends(get_service)):
    return Response(
        service.export_application(user.id, app_id),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="application-resume.pdf"'},
    )


@router.get("/dashboard", tags=["dashboard"])
def dashboard(user=Depends(get_user), service=Depends(get_service)):
    result = service.dashboard(user.id)
    result["upcoming"] = [output(r) for r in result["upcoming"]]
    return result


@router.get("/account/export", tags=["account"])
def export_account(user=Depends(get_user), service=Depends(get_service)):
    payload = {
        kind: [output(r) for r in records]
        for kind, records in service.export_account(user.id).items()
    }
    return Response(
        json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="careerflow-data.json"'},
    )


@router.delete("/account", tags=["account"], status_code=204)
def delete_account(response: Response, user=Depends(get_user), accounts=Depends(get_accounts)):
    accounts.delete(user.id)
    response.delete_cookie("career_access", path="/")


@router.patch("/auth/me", tags=["auth"])
def rename_profile(body: ProfileUpdate, user=Depends(get_user), accounts=Depends(get_accounts)):
    return public_user(accounts.rename(user, body.name))


@router.patch("/resumes/{resume_id}", tags=["resumes"])
def rename_resume(
    resume_id: str, body: ResumeRename, user=Depends(get_user), service=Depends(get_service)
):
    return output(service.rename_resume(user.id, resume_id, body.title, body.expected_revision))


@router.delete("/resumes/{resume_id}", tags=["resumes"], status_code=204)
def delete_resume(resume_id: str, user=Depends(get_user), service=Depends(get_service)):
    service.delete_resume(user.id, resume_id)
