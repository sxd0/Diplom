from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select

from app.application.services import CareerService
from app.infrastructure.database import SessionFactory, SQLUnitOfWork, UserRow
from app.infrastructure.security import password_hash
from app.infrastructure.settings import settings

DEMO_CONTENT = {
    "name": "Александр Смирнов",
    "role": "Python Backend Developer",
    "email": "alex@example.com",
    "phone": "+7 (900) 000-00-00",
    "city": "Москва",
    "summary": "Разрабатываю серверные приложения на Python. Интересуюсь надёжностью сервисов и работой с данными.",
    "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Redis"],
    "education": "Университет · Информатика и вычислительная техника · 2023–2027",
    "facts": [
        {
            "id": "fact-api",
            "title": "Сервис учёта заказов",
            "organization": "Учебный проект",
            "period": "2025–2026",
            "description": "Разработал REST API на Python и FastAPI для учёта заказов. "
            "Настроил хранение данных в PostgreSQL и миграции Alembic. Добавил интеграционные тесты на pytest.",
        },
        {
            "id": "fact-infra",
            "title": "Развёртывание приложения",
            "organization": "Учебный проект",
            "period": "2026",
            "description": "Подготовил Docker Compose для приложения и базы данных. "
            "Использовал Git для работы с изменениями. Настроил кэширование справочников через Redis.",
        },
    ],
}

DEMO_VACANCIES = [
    {
        "company": "Север Технологии",
        "title": "Python Backend Developer",
        "salary": "120 000–180 000 ₽",
        "location": "Москва · гибрид",
        "url": "",
        "description": "Команда развивает сервис обработки заказов.\nТребования:\n"
        "Python и FastAPI для разработки REST API.\nОпыт PostgreSQL и SQL.\n"
        "Docker, Git, интеграционное тестирование и pytest.\nБудет плюсом Redis и Kafka.",
    },
    {
        "company": "Точка Данных",
        "title": "Backend-разработчик Python",
        "salary": "От 140 000 ₽",
        "location": "Удалённо",
        "url": "",
        "description": "Разрабатываем внутренние инструменты аналитиков.\nНужны Python, Django и PostgreSQL.\n"
        "Важны Git, Linux, тестирование.\nБудет плюсом настройка CI/CD и работа с Docker.",
    },
    {
        "company": "Контур Лаб",
        "title": "Junior Backend Developer",
        "salary": "90 000–130 000 ₽",
        "location": "Санкт-Петербург · удалённо",
        "url": "",
        "description": "Ищем начинающего разработчика.\nТребования: Python, REST API, Git, PostgreSQL.\n"
        "Рассматриваем учебные проекты. Плюсом будут Docker и Redis.",
    },
]


def seed():
    with SessionFactory() as session:
        if session.scalar(select(UserRow).where(UserRow.email == "demo@careerflow.local")):
            return
        user = UserRow(
            id=str(uuid4()),
            email="demo@careerflow.local",
            name="Александр",
            password_hash=password_hash("DemoCareer2026!"),
        )
        session.add(user)
        session.flush()
        uow = SQLUnitOfWork(session)
        service = CareerService(uow)
        resume = service.create_resume(user.id, "Backend · основное резюме", DEMO_CONTENT)
        for index, data in enumerate(DEMO_VACANCIES):
            vacancy = uow.records.add("vacancies", user.id, data)
            uow.commit()
            application = service.create_application(
                user.id,
                vacancy.id,
                resume.data["current_version_id"],
                "Демонстрационные данные: компания и вакансия вымышлены.",
            )
            status = ["interview", "applied", "saved"][index]
            next_at = (datetime.now(UTC) + timedelta(days=index + 1)).isoformat()
            service.update_application(
                user.id,
                application.id,
                {
                    "status": status,
                    "next_action_at": next_at,
                    "expected_revision": application.row_revision,
                },
            )
            if index == 0 and settings.analysis_provider in {"stub", "demo"}:
                service.enqueue_analysis(user.id, resume.data["current_version_id"], vacancy.id)


if __name__ == "__main__":
    seed()
