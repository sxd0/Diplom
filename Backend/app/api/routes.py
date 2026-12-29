from fastapi import APIRouter

from app.api.routers import (
    analyses,
    applications,
    auth,
    imports,
    resumes,
    system,
    vacancies,
    workspace,
)

router = APIRouter(prefix="/api")
router.include_router(system.router)
router.include_router(auth.router)
router.include_router(resumes.router)
router.include_router(vacancies.router)
router.include_router(analyses.router)
router.include_router(applications.router)
router.include_router(workspace.router)
router.include_router(imports.router)
