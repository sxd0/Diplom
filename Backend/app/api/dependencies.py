"""Composition root: bind infrastructure to application-owned ports."""

from fastapi import Cookie, Depends

from app.application.accounts import AccountService
from app.application.services import CareerService
from app.infrastructure.analysis_budget import SQLAnalysisPolicy
from app.infrastructure.database import SessionFactory, SQLUnitOfWork
from app.infrastructure.documents import ResumeExporter, extract_text
from app.infrastructure.providers import get_provider
from app.infrastructure.security import JWTTokenCodec, PasswordHasher
from app.infrastructure.settings import settings


def get_session():
    with SessionFactory() as session:
        yield session


def get_accounts(session=Depends(get_session)):
    return AccountService(SQLUnitOfWork(session), PasswordHasher(), JWTTokenCodec())


def get_user(accounts=Depends(get_accounts), career_access: str | None = Cookie(default=None)):
    return accounts.authenticate(career_access)


def get_service(session=Depends(get_session)):
    return CareerService(
        SQLUnitOfWork(session),
        ResumeExporter(),
        extract_text,
        SQLAnalysisPolicy(session, get_provider(settings), settings),
    )


def check_database(session=Depends(get_session)):
    from sqlalchemy import select

    session.execute(select(1))
