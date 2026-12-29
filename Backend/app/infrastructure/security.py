import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from app.domain.entities import AuthenticationError
from app.infrastructure.settings import settings


def password_hash(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return f"scrypt${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    _, salt, digest = stored.split("$")
    actual = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return hmac.compare_digest(actual, digest)


class PasswordHasher:
    hash = staticmethod(password_hash)
    verify = staticmethod(verify_password)


class JWTTokenCodec:
    def __init__(self, config=settings):
        self.config = config
        if len(config.jwt_secret.encode()) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 bytes")
        if not 1 <= config.jwt_ttl_minutes <= 1440:
            raise ValueError("JWT_TTL_MINUTES must be between 1 and 1440")

    def issue(self, user_id: str) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": user_id,
                "iat": now,
                "exp": now + timedelta(minutes=self.config.jwt_ttl_minutes),
                "iss": self.config.jwt_issuer,
                "aud": self.config.jwt_audience,
                "type": "access",
            },
            self.config.jwt_secret,
            algorithm="HS256",
        )

    def subject(self, token: str) -> str:
        try:
            claims = jwt.decode(
                token,
                self.config.jwt_secret,
                algorithms=["HS256"],
                issuer=self.config.jwt_issuer,
                audience=self.config.jwt_audience,
                options={"require": ["sub", "exp", "iat", "iss", "aud", "type"]},
            )
            if claims["type"] != "access" or not isinstance(claims["sub"], str):
                raise jwt.InvalidTokenError()
            return claims["sub"]
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Время входа истекло. Войдите снова.") from exc


class VacancyProof:
    def __init__(self, config=settings):
        self.config = config

    def issue(self, fields):
        return jwt.encode(
            {
                "digest": self._digest(fields),
                "type": "hh-preview",
                "iss": self.config.jwt_issuer,
                "aud": self.config.jwt_audience,
                "exp": datetime.now(UTC) + timedelta(minutes=15),
            },
            self.config.jwt_secret,
            algorithm="HS256",
        )

    def verify(self, fields, token):
        try:
            claims = jwt.decode(
                token,
                self.config.jwt_secret,
                algorithms=["HS256"],
                issuer=self.config.jwt_issuer,
                audience=self.config.jwt_audience,
                options={"require": ["digest", "type", "iss", "aud", "exp"]},
            )
            return claims["type"] == "hh-preview" and hmac.compare_digest(
                claims["digest"], self._digest(fields)
            )
        except (jwt.InvalidTokenError, TypeError):
            return False

    @staticmethod
    def _digest(fields):
        return hashlib.sha256(
            json.dumps(fields, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
