"""Conservative, deterministic hints for an editable import preview."""

import re


def resume_preview(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    content = dict(
        name="", role="", email="", phone="", city="", summary="", skills=[], facts=[], education=""
    )
    warnings = [
        "Поля предложены простыми правилами без ИИ. Проверьте их до сохранения.",
        "Опыт и проекты не распределены автоматически: перенесите их из исходного текста.",
    ]
    email = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    phone = re.search(r"(?<!\d)(?:\+7|8)[ ()\d-]{9,20}\d", text)
    if email:
        content["email"] = email.group()[:254]
    if phone:
        digits = re.sub(r"\D", "", phone.group())
        if len(digits) == 11:
            content["phone"] = phone.group().strip()[:60]
    for line in lines[:8]:
        if (
            re.fullmatch(r"[А-ЯЁA-Z][а-яёa-z-]+(?: [А-ЯЁA-Z][а-яёa-z-]+){1,2}", line)
            and len(line) <= 150
        ):
            content["name"] = line
            break
    labels = {"должность": "role", "желаемая должность": "role", "город": "city"}
    sections = {
        "о себе": "summary",
        "образование": "education",
        "навыки": "skills",
        "ключевые навыки": "skills",
    }
    active, chunks = None, {"summary": [], "education": [], "skills": []}
    for line in lines:
        low = line.lower().rstrip(":")
        match = re.match(r"^(Желаемая должность|Должность|Город)\s*:\s*(.+)$", line, re.I)
        if match:
            content[labels[match[1].lower()]] = match[2][
                : 150 if "должность" in match[1].lower() else 120
            ]
            active = None
        elif low in sections:
            active = sections[low]
        elif low in {"опыт", "опыт работы", "проекты", "контакты", "рекомендации"}:
            active = None
        elif active:
            chunks[active].append(line)
    content["summary"] = "\n".join(chunks["summary"])[:4000]
    content["education"] = "\n".join(chunks["education"])[:3000]
    content["skills"] = list(
        dict.fromkeys(
            x.strip()[:100] for x in re.split(r"[,;\n]", "\n".join(chunks["skills"])) if x.strip()
        )
    )[:80]
    if not content["name"]:
        warnings.append("Имя не определено. Заполните его вручную.")
    if len(text) >= 50000:
        warnings.append(
            "Длинный текст ограничен 50000 символами. Сверьте результат с исходным файлом."
        )
    return content, warnings
