from fastapi import APIRouter, Depends, File, UploadFile

from app.api.dependencies import get_imports, get_user

router = APIRouter()


@router.post("/documents/extract", tags=["resumes"])
def import_document(
    file: UploadFile = File(...), user=Depends(get_user), service=Depends(get_imports)
):
    data = file.file.read(5_000_001)
    return service.import_document(file.filename or "", data)
