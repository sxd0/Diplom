"""Permissions for transferring the selected material to an external model."""

from urllib.parse import urlsplit

from app.domain.entities import DomainError


def require_external_permission(vacancy: dict, consent: bool):
    host = (urlsplit(vacancy.get("url", "")).hostname or "").lower()
    if vacancy.get("source") == "hh_api" or host == "hh.ru" or host.endswith(".hh.ru"):
        raise DomainError(
            "Передача материалов hh.ru внешней модели недоступна. Используйте ручное редактирование."
        )
    if not consent:
        raise DomainError("Подтвердите передачу выбранных текстов внешней модели для этого анализа")
