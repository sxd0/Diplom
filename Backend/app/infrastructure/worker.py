"""Persistent DB queue. PostgreSQL workers claim jobs with SKIP LOCKED."""

import logging
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.application.analysis import AnalyzeResume
from app.infrastructure.analysis_budget import settle_usage
from app.infrastructure.database import AnalysisRow, SessionFactory, timestamp
from app.infrastructure.providers import get_provider, provider_signature
from app.infrastructure.settings import settings

logger = logging.getLogger(__name__)


def process_one(factory=SessionFactory, provider=None) -> bool:
    with factory() as session:
        cutoff = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
        stale = session.scalars(
            select(AnalysisRow).where(
                AnalysisRow.status == "processing", AnalysisRow.updated_at < cutoff
            )
        ).all()
        for row in stale:
            settle_usage(session, row.owner_id, row.data, row.data.get("reserved_tokens", 0))
            row.status = "failed"
            row.data = {
                **row.data,
                "status": "failed",
                "error": "Обработка прервана. Повторите анализ.",
            }
        row = session.scalar(
            select(AnalysisRow)
            .where(AnalysisRow.status == "queued")
            .order_by(AnalysisRow.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not row:
            session.commit()
            return False
        record_id, payload = row.id, dict(row.data)
        row.status = "processing"
        row.updated_at = timestamp()
        row.data = {**payload, "status": "processing"}
        session.commit()
    gateway = provider or get_provider(settings)
    try:
        if getattr(gateway, "billable", False) and not payload.get("external_consent_at"):
            raise ValueError("External processing consent is missing")
        if (
            payload.get("provider_signature")
            and provider_signature(gateway, settings) != payload["provider_signature"]
        ):
            raise ValueError("Provider configuration changed after queue admission")
        result = AnalyzeResume(gateway).execute(
            payload["resume_snapshot"], payload["vacancy_snapshot"]
        )
        status, error = "completed", None
    except Exception as exc:
        logger.warning("Analysis %s failed (%s)", record_id, type(exc).__name__)
        result, status, error = (
            None,
            "failed",
            "Не удалось выполнить анализ. Повторите позже; сохранённые документы доступны.",
        )
    with factory() as session:
        row = session.get(AnalysisRow, record_id)
        if row and row.status == "processing":
            actual = getattr(gateway, "last_usage", 0)
            if (
                status == "failed"
                and payload.get("reserved_tokens")
                and not actual
                and getattr(gateway, "request_started", False)
            ):
                actual = payload["reserved_tokens"]
            settle_usage(session, row.owner_id, payload, actual)
            row.status = status
            row.data = {
                **payload,
                "status": status,
                "result": result,
                "error": error,
                "used_tokens": actual,
            }
            row.updated_at = timestamp()
            session.commit()
    return True


def loop(stop=None):
    while stop is None or not stop.is_set():
        try:
            worked = process_one()
        except Exception as exc:
            logger.warning("Queue poll failed (%s)", type(exc).__name__)
            worked = False
        if not worked:
            if stop:
                stop.wait(0.5)
            else:
                time.sleep(0.5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    loop()
