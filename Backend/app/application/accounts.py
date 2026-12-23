"""Account scenarios depend on application ports, never HTTP or ORM."""

from uuid import uuid4

from app.application.ports import PasswordHasher, TokenCodec, UnitOfWork
from app.domain.entities import AuthenticationError, RevisionConflict, User


class AccountService:
    def __init__(self, uow: UnitOfWork, passwords: PasswordHasher, tokens: TokenCodec):
        self.uow, self.passwords, self.tokens = uow, passwords, tokens

    def register(self, email, name, password):
        email = email.strip().lower()
        if self.uow.users.by_email(email):
            raise RevisionConflict("Аккаунт с таким адресом уже существует")
        user = User(str(uuid4()), email, name.strip(), self.passwords.hash(password))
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
