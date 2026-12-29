from fastapi import APIRouter, Depends

from app.api.dependencies import check_database, get_meta

router = APIRouter()


@router.get("/health", tags=["system"])
def health(_=Depends(check_database)):
    return {"status": "ok"}


@router.get("/meta", tags=["system"])
def meta(metadata=Depends(get_meta)):
    return metadata
