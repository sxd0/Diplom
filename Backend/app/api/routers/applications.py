from fastapi import APIRouter, Depends, Response

from app.api.dependencies import get_applications, get_user
from app.api.presenters import output
from app.api.schemas import (
    ApplicationCreate,
    ApplicationUpdate,
    EventCreate,
)

router = APIRouter()


@router.get("/applications", tags=["applications"])
def applications(user=Depends(get_user), service=Depends(get_applications)):
    return [output(r) for r in service.list_records("applications", user.id)]


@router.post("/applications", tags=["applications"], status_code=201)
def create_application(
    body: ApplicationCreate, user=Depends(get_user), service=Depends(get_applications)
):
    return output(service.create_application(user.id, body.vacancy_id, body.version_id, body.note))


@router.patch("/applications/{app_id}", tags=["applications"])
def patch_application(
    app_id: str, body: ApplicationUpdate, user=Depends(get_user), service=Depends(get_applications)
):
    patch = body.model_dump(mode="json", exclude_unset=True)
    return output(service.update_application(user.id, app_id, patch))


@router.get("/applications/{app_id}/events", tags=["applications"])
def events(app_id: str, user=Depends(get_user), service=Depends(get_applications)):
    return [output(r) for r in service.events(user.id, app_id)]


@router.post("/applications/{app_id}/events", tags=["applications"], status_code=201)
def add_event(
    app_id: str, body: EventCreate, user=Depends(get_user), service=Depends(get_applications)
):
    return output(service.add_event(user.id, app_id, body.text))


@router.get("/applications/{app_id}/export", tags=["applications"])
def export_snapshot(app_id: str, user=Depends(get_user), service=Depends(get_applications)):
    return Response(
        service.export_application(user.id, app_id),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="application-resume.pdf"'},
    )
