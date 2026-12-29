from fastapi import APIRouter, Depends, Response

from app.api.dependencies import get_resumes, get_user
from app.api.presenters import output
from app.api.schemas import (
    ResumeCreate,
    ResumeRename,
    ResumeUpdate,
)

router = APIRouter()


@router.get("/resumes", tags=["resumes"])
def resumes(user=Depends(get_user), service=Depends(get_resumes)):
    return [output(r) for r in service.list_records("resumes", user.id)]


@router.post("/resumes", tags=["resumes"], status_code=201)
def create_resume(body: ResumeCreate, user=Depends(get_user), service=Depends(get_resumes)):
    return output(service.create_resume(user.id, body.title, body.content.model_dump()))


@router.get("/resumes/{resume_id}", tags=["resumes"])
def get_resume(resume_id: str, user=Depends(get_user), service=Depends(get_resumes)):
    resume, versions, current = service.resume_details(user.id, resume_id)
    return {**output(resume), "versions": [output(v) for v in versions], "current": output(current)}


@router.post("/resumes/{resume_id}/versions", tags=["resumes"], status_code=201)
def revise_resume(
    resume_id: str, body: ResumeUpdate, user=Depends(get_user), service=Depends(get_resumes)
):
    return output(
        service.revise_resume(
            user.id, resume_id, body.content.model_dump(), body.label, body.expected_revision
        )
    )


@router.get("/versions/{version_id}", tags=["resumes"])
def get_version(version_id: str, user=Depends(get_user), service=Depends(get_resumes)):
    return output(service.require("versions", version_id, user.id))


@router.get("/versions/{version_id}/export", tags=["resumes"])
def export_version(
    version_id: str, format: str = "pdf", user=Depends(get_user), service=Depends(get_resumes)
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


@router.patch("/resumes/{resume_id}", tags=["resumes"])
def rename_resume(
    resume_id: str, body: ResumeRename, user=Depends(get_user), service=Depends(get_resumes)
):
    return output(service.rename_resume(user.id, resume_id, body.title, body.expected_revision))


@router.delete("/resumes/{resume_id}", tags=["resumes"], status_code=204)
def delete_resume(resume_id: str, user=Depends(get_user), service=Depends(get_resumes)):
    service.delete_resume(user.id, resume_id)
