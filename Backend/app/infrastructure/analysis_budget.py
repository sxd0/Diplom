"""Durable request deduplication and per-account daily token reservations."""

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import select

from app.domain.entities import BudgetExceeded, DomainError, PayloadTooLarge
from app.infrastructure.database import AIUsageRow, AnalysisRow, UserRow, record_from_row
from app.infrastructure.providers import provider_signature


class SQLAnalysisPolicy:
    def __init__(self, session, provider, config):
        self.session, self.provider, self.config = session, provider, config

    def prepare(self, owner, version, vacancy):
        self.session.execute(
            select(UserRow.id).where(UserRow.id == owner).with_for_update()
        ).scalar_one()
        content = json.dumps(
            {"resume": version.data["content"], "vacancy": vacancy.data}, ensure_ascii=False
        )
        if len(content) > self.config.ai_max_input_chars:
            raise PayloadTooLarge("Для анализа сократите описание вакансии или резюме")
        identity = {
            "owner": owner,
            "version": version.id,
            "vacancy": vacancy.id,
            "content": content,
            "provider": type(self.provider).__name__,
            "model": self.provider.model,
            "prompt": self.provider.prompt_version,
            "signature": provider_signature(self.provider, self.config),
        }
        key = hashlib.sha256(
            json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        existing = self.session.scalar(select(AnalysisRow).where(AnalysisRow.cache_key == key))
        if existing and existing.status in {"queued", "processing", "completed"}:
            self.session.commit()
            return record_from_row(existing), {}
        if existing:
            existing.cache_key = None
            existing.data = {**existing.data, "cache_key": None}
            self.session.flush()
        if self.provider.billable and not self.config.deepseek_api_key:
            raise DomainError(
                "Анализ временно недоступен. Можно продолжить редактирование резюме и работу с откликами."
            )
        reserved = (
            self.provider.reservation(version.data["content"], vacancy.data)
            if self.provider.billable
            else 0
        )
        day = datetime.now(UTC).date().isoformat()
        usage = self.session.get(AIUsageRow, (owner, day))
        if usage is None:
            usage = AIUsageRow(owner_id=owner, day=day, used=0, reserved=0)
            self.session.add(usage)
        if usage.used + usage.reserved + reserved > self.config.ai_daily_token_limit:
            raise BudgetExceeded(
                "Дневной лимит анализа исчерпан. Попробуйте завтра или сократите текст."
            )
        usage.reserved += reserved
        return None, {
            "cache_key": key,
            "budget_day": day,
            "reserved_tokens": reserved,
            "provider_model": self.provider.model,
            "provider_signature": provider_signature(self.provider, self.config),
            "provider_type": "deepseek" if self.provider.billable else "stub",
        }


def settle_usage(session, owner, payload, actual):
    reserved = payload.get("reserved_tokens", 0)
    if not reserved:
        return
    session.execute(
        select(UserRow.id).where(UserRow.id == owner).with_for_update()
    ).scalar_one_or_none()
    usage = session.get(AIUsageRow, (owner, payload["budget_day"]))
    if usage:
        usage.reserved = max(0, usage.reserved - reserved)
        usage.used += max(0, int(actual))
