"""Validate and apply user-selected changes without persistence or providers."""

from copy import deepcopy

from app.domain.entities import DomainError, RevisionConflict


def apply_resume_changes(
    source_content: dict, suggestions: list[dict], suggestion_ids: list[str]
) -> dict:
    content = deepcopy(source_content)
    available = {s["id"]: s for s in suggestions}
    if not suggestion_ids or any(s not in available for s in suggestion_ids):
        raise DomainError("Выберите существующие предложения")
    targets = [
        (
            available[sid]["type"],
            available[sid].get("fact_id") if available[sid]["type"] == "fact" else None,
        )
        for sid in dict.fromkeys(suggestion_ids)
    ]
    if len(targets) != len(set(targets)):
        raise DomainError("Выберите одно предложение для каждого раздела или записи опыта")
    for sid in dict.fromkeys(suggestion_ids):
        s = available[sid]
        if not isinstance(s.get("after"), str) or not 1 <= len(s["after"]) <= 4000:
            raise DomainError("Предложенный текст имеет недопустимый размер")
        if s["type"] == "fact" and s.get("fact_id") not in s.get("fact_ids", []):
            raise DomainError("Изменяемая запись опыта должна входить в источники предложения")
        facts = {f["id"] for f in content.get("facts", [])}
        if not s.get("fact_ids") or any(fid not in facts for fid in s["fact_ids"]):
            raise DomainError("Предложение не содержит корректных ссылок на опыт")
        if s["type"] == "summary":
            if content.get("summary", "") != s["before"]:
                raise RevisionConflict("Исходный раздел изменён")
            content["summary"] = s["after"]
        elif s["type"] == "fact":
            fact = next((f for f in content["facts"] if f["id"] == s["fact_id"]), None)
            if not fact or fact["description"] != s["before"]:
                raise RevisionConflict("Исходный фрагмент изменён")
            fact["description"] = s["after"]
        else:
            raise DomainError("Неизвестный тип предложения")
    return content
