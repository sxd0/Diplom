def output(record):
    return {
        "id": record.id,
        "row_revision": record.row_revision,
        **record.data,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


def set_cookie(response, token, max_age, secure):
    response.set_cookie(
        "career_access",
        token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


def public_user(user, agreement_version):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "hh_agreement_accepted": bool(
            user.hh_agreement_at and user.hh_agreement_version == agreement_version
        ),
        "hh_agreement_version": user.hh_agreement_version,
    }
