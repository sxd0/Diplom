"""Account scenarios depend on application ports, never HTTP or ORM."""

from datetime import UTC, datetime
from uuid import uuid4

from app.application.ports import PasswordHasher, TokenCodec, UnitOfWork
from app.domain.entities import (
    AuthenticationError,
    DomainError,
    IntegrationNotConfigured,
    RevisionConflict,
    User,
)


class AccountService:
    def __init__(
        self,
        uow: UnitOfWork,
        passwords: PasswordHasher,
        tokens: TokenCodec,
        hh_enabled=False,
        agreement_version="hh-offer-v1",
    ):
        self.uow, self.passwords, self.tokens = uow, passwords, tokens
        self.hh_enabled, self.agreement_version = hh_enabled, agreement_version

    def register(self, email, name, password, hh_agreement_accepted=False):
        if self.hh_enabled and not hh_agreement_accepted:
            raise DomainError("Для использования интеграции hh.ru примите оферту сервиса")
        email = email.strip().lower()
        if self.uow.users.by_email(email):
            raise RevisionConflict("Аккаунт с таким адресом уже существует")
        user = User(str(uuid4()), email, name.strip(), self.passwords.hash(password))
        if self.hh_enabled and hh_agreement_accepted:
            user.hh_agreement_at = datetime.now(UTC).isoformat()
            user.hh_agreement_version = self.agreement_version
        self.uow.users.add(user)
        self.uow.commit()
        return user, self.tokens.issue(user.id)

    def login(self, email, password):
        user = self.uow.users.by_email(email.strip().lower())
        fallback = "scrypt$00000000000000000000000000000000$" + "0" * 128
        valid = self.passwords.verify(password, user.password_hash if user else fallback)
        if not user or not valid:
            raise AuthenticationError("Неверная почта или пароль")
        return user, self.tokens.issue(user.id)

    def authenticate(self, token):
        if not token:
            raise AuthenticationError("Войдите в аккаунт")
        user = self.uow.users.get(self.tokens.subject(token))
        if not user:
            raise AuthenticationError("Пользователь не найден")
        return user

    def rename(self, user, name):
        user.name = name.strip()
        self.uow.users.save(user)
        self.uow.commit()
        return user

    def delete(self, user_id):
        self.uow.users.remove(user_id)
        self.uow.commit()

    def accept_hh_agreement(self, user):
        if not self.hh_enabled:
            raise DomainError("Интеграция hh.ru пока недоступна")
        user.hh_agreement_at = datetime.now(UTC).isoformat()
        user.hh_agreement_version = self.agreement_version
        self.uow.users.save(user)
        self.uow.commit()
        return user

    def require_hh_agreement(self, user):
        if not self.hh_enabled:
            raise IntegrationNotConfigured(
                "Импорт hh.ru пока недоступен. Используйте ручной ввод вакансии."
            )
        if not user.hh_agreement_at or user.hh_agreement_version != self.agreement_version:
            raise DomainError("Для импорта примите действующую оферту hh.ru")
