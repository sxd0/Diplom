"""Composition root: bind infrastructure to application-owned ports."""

from fastapi import Cookie, Depends

from app.application.accounts import AccountService
from app.application.services import CareerService
from app.infrastructure.analysis_budget import SQLAnalysisPolicy
from app.infrastructure.database import SessionFactory, SQLUnitOfWork
from app.infrastructure.documents import ResumeExporter, extract_text
from app.infrastructure.hh import HHVacancySource
from app.infrastructure.providers import get_provider
from app.infrastructure.security import JWTTokenCodec, PasswordHasher, VacancyProof
from app.infrastructure.settings import settings

hh_source = HHVacancySource(settings)


def get_session():
    with SessionFactory() as session:
        yield session


def get_accounts(session=Depends(get_session)):
    return AccountService(
        SQLUnitOfWork(session),
        PasswordHasher(),
        JWTTokenCodec(),
        bool(settings.hh_enabled and settings.hh_app_registered and settings.hh_user_agent),
        settings.hh_agreement_version,
    )


def get_user(accounts=Depends(get_accounts), career_access: str | None = Cookie(default=None)):
    return accounts.authenticate(career_access)


def get_service(session=Depends(get_session)):
    return CareerService(
        SQLUnitOfWork(session),
        ResumeExporter(),
        extract_text,
        SQLAnalysisPolicy(session, get_provider(settings), settings),
        vacancy_source=hh_source,
        vacancy_proof=VacancyProof(),
    )


def check_database(session=Depends(get_session)):
    from sqlalchemy import select

    session.execute(select(1))


def get_resumes(service=Depends(get_service)):
    return service.resumes


def get_analyses(service=Depends(get_service)):
    return service.analyses


def get_applications(service=Depends(get_service)):
    return service.applications


def get_vacancies(service=Depends(get_service)):
    return service.vacancies


def get_workspace(service=Depends(get_service)):
    return service.workspace


def get_imports(service=Depends(get_service)):
    return service.imports


def get_meta():
    return {
        "name": "CareerFlow",
        "version": "1.0.0",
        "analysis_provider": settings.analysis_provider,
        "model": settings.deepseek_model if settings.analysis_provider == "deepseek" else None,
        "demo_available": settings.seed_demo,
        "hh_enabled": bool(
            settings.hh_enabled and settings.hh_app_registered and settings.hh_user_agent
        ),
        "hh_agreement_version": settings.hh_agreement_version,
        "hh_agreement_url": settings.hh_agreement_url,
    }


def get_cookie_options():
    return {"max_age": settings.jwt_ttl_minutes * 60, "secure": settings.cookie_secure}
