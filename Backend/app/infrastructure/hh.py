"""Official public hh API. User input selects an ID, never a fetch destination."""

import copy
import re
import threading
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

from app.domain.entities import (
    DomainError,
    ExternalRateLimit,
    ExternalServiceUnavailable,
    IntegrationNotConfigured,
    NotFound,
    VacancyPreview,
)


def vacancy_id(source: str) -> str:
    source = source.strip()
    if re.fullmatch(r"[0-9]{1,20}", source):
        return source
    try:
        url = urlsplit(source)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username
            or url.password
            or url.port not in (None, 443)
            or url.fragment
        ):
            raise ValueError()
        host = url.hostname.lower()
        if host != "hh.ru" and not host.endswith(".hh.ru"):
            raise ValueError()
        pattern = (
            r"/vacancies/([0-9]{1,20})/?" if host == "api.hh.ru" else r"/vacancy/([0-9]{1,20})/?"
        )
        match = re.fullmatch(pattern, url.path)
        if not match:
            raise ValueError()
        return match[1]
    except ValueError as exc:
        raise DomainError("Укажите числовой ID или HTTPS-ссылку на вакансию hh.ru") from exc


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif tag in {"p", "br", "li", "div", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        elif tag in {"p", "li", "div"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_html(value):
    parser = PlainHTML()
    parser.feed(str(value or ""))
    return "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())


def retry_seconds(value):
    try:
        if str(value).isdigit():
            seconds = int(value)
        else:
            seconds = int(
                (parsedate_to_datetime(value).astimezone(UTC) - datetime.now(UTC)).total_seconds()
            )
    except (ValueError, TypeError, OverflowError):
        seconds = 60
    return max(1, min(seconds, 3600))


class HHVacancySource:
    """Shared per API process: small TTL cache and cooldown; never automatic retries."""

    def __init__(self, config, transport=None):
        self.config, self.transport = config, transport
        self._lock = threading.Lock()
        self._cache, self._cooldown = {}, 0.0

    def preview(self, source):
        identifier = vacancy_id(source)
        if (
            not self.config.hh_enabled
            or not self.config.hh_app_registered
            or not self.config.hh_user_agent.strip()
        ):
            raise IntegrationNotConfigured(
                "Импорт hh.ru пока не настроен. Вставьте текст вакансии вручную."
            )
        with self._lock:
            now = time.monotonic()
            if now < self._cooldown:
                raise ExternalRateLimit(
                    "hh.ru ограничил запросы. Повторите позже или используйте ручной ввод.",
                    max(1, int(self._cooldown - now)),
                )
            if identifier in self._cache and self._cache[identifier][0] > now:
                return copy.deepcopy(self._cache[identifier][1])
            try:
                with httpx.Client(
                    timeout=self.config.hh_timeout, follow_redirects=False, transport=self.transport
                ) as client:
                    response = client.get(
                        "https://api.hh.ru/vacancies/" + identifier,
                        headers={
                            "HH-User-Agent": self.config.hh_user_agent,
                            "User-Agent": self.config.hh_user_agent,
                            "Accept": "application/json",
                        },
                    )
                if response.status_code == 429:
                    wait = retry_seconds(response.headers.get("Retry-After"))
                    self._cooldown = now + wait
                    raise ExternalRateLimit(
                        "hh.ru ограничил запросы. Повторите позже или используйте ручной ввод.",
                        wait,
                    )
                if response.status_code in {404, 410}:
                    raise NotFound("Вакансия hh.ru недоступна. Можно заполнить её вручную.")
                if response.status_code != 200:
                    raise ExternalServiceUnavailable(
                        "hh.ru не предоставил вакансию. Можно заполнить её вручную."
                    )
                if len(response.content) > 2_000_000:
                    raise ValueError("Oversized source response")
                data = response.json()
                result = self._convert(data, identifier)
            except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ExternalServiceUnavailable(
                    "Не удалось получить вакансию hh.ru. Используйте ручной ввод."
                ) from exc
            if len(self._cache) >= 128:
                self._cache.pop(next(iter(self._cache)))
            self._cache[identifier] = (time.monotonic() + 300, result)
            return copy.deepcopy(result)

    def _convert(self, data, identifier):
        if data.get("archived"):
            raise ExternalServiceUnavailable(
                "Архивная вакансия недоступна для импорта. Проверьте источник hh.ru."
            )
        warnings = [
            "Проверьте импортированные поля перед сохранением. Текст объявления преобразован из HTML."
        ]
        salary = data.get("salary") or {}
        limits = [str(salary.get(key)) for key in ("from", "to") if salary.get(key) is not None]
        pay = " — ".join(limits)
        if pay:
            pay += " " + str(salary.get("currency") or "")
            if salary.get("gross") is not None:
                pay += " до вычета налогов" if salary["gross"] else " на руки"
        url = "https://hh.ru/vacancy/" + identifier
        fields = {
            "source": "hh_api",
            "company": str((data.get("employer") or {}).get("name") or "")[:150],
            "title": str(data.get("name") or "")[:200],
            "description": plain_html(data.get("description")),
            "url": url,
            "salary": pay[:150],
            "location": str((data.get("area") or {}).get("name") or "")[:150],
        }
        if not fields["company"] or not fields["title"] or len(fields["description"]) < 20:
            raise ExternalServiceUnavailable(
                "В объявлении недостаточно полей для импорта. Откройте источник и используйте ручной ввод."
            )
        if len(fields["description"]) > 14000:
            raise ExternalServiceUnavailable(
                "Описание вакансии превышает лимит импорта. Откройте объявление на hh.ru."
            )
        return VacancyPreview(
            fields, {"provider": "hh", "external_id": identifier, "url": url}, warnings
        )
