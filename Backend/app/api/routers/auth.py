from fastapi import APIRouter, Depends, Response

from app.api.dependencies import get_accounts, get_cookie_options, get_user
from app.api.presenters import public_user, set_cookie
from app.api.schemas import (
    Credentials,
    HHAgreementInput,
    ProfileUpdate,
    Registration,
)

router = APIRouter()


@router.post("/auth/register", tags=["auth"], status_code=201)
def register(
    body: Registration,
    response: Response,
    accounts=Depends(get_accounts),
    cookie=Depends(get_cookie_options),
):
    user, token = accounts.register(
        body.email, body.name, body.password, body.hh_agreement_accepted
    )
    set_cookie(response, token, **cookie)
    return public_user(user, accounts.agreement_version)


@router.post("/auth/login", tags=["auth"])
def login(
    body: Credentials,
    response: Response,
    accounts=Depends(get_accounts),
    cookie=Depends(get_cookie_options),
):
    user, token = accounts.login(body.email, body.password)
    set_cookie(response, token, **cookie)
    return public_user(user, accounts.agreement_version)


@router.post("/auth/logout", tags=["auth"], status_code=204)
def logout(response: Response):
    response.delete_cookie("career_access", path="/")


@router.get("/auth/me", tags=["auth"])
def me(user=Depends(get_user), accounts=Depends(get_accounts)):
    return public_user(user, accounts.agreement_version)


@router.patch("/auth/me", tags=["auth"])
def rename_profile(body: ProfileUpdate, user=Depends(get_user), accounts=Depends(get_accounts)):
    return public_user(accounts.rename(user, body.name), accounts.agreement_version)


@router.post("/auth/hh-agreement", tags=["auth"])
def accept_hh(body: HHAgreementInput, user=Depends(get_user), accounts=Depends(get_accounts)):
    return public_user(accounts.accept_hh_agreement(user), accounts.agreement_version)
