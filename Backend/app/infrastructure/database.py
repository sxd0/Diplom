from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    delete,
    event,
    select,
    update,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column, sessionmaker

from app.domain.entities import (
    Analysis,
    Application,
    ApplicationEvent,
    Resume,
    ResumeVersion,
    RevisionConflict,
    User,
    Vacancy,
)
from app.infrastructure.settings import settings


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(Text)
    hh_agreement_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    hh_agreement_version: Mapped[str | None] = mapped_column(String(80), nullable=True)


class AIUsageRow(Base):
    __tablename__ = "ai_daily_usage"
    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AIGlobalUsageRow(Base):
    __tablename__ = "ai_global_daily_usage"
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class RecordColumns:
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))
    row_revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    @declared_attr.directive
    def __mapper_args__(cls):
        return {"version_id_col": cls.row_revision}


class ResumeRow(RecordColumns, Base):
    __tablename__ = "resumes"


class VersionRow(RecordColumns, Base):
    __tablename__ = "resume_versions"
    resume_id: Mapped[str] = mapped_column(ForeignKey("resumes.id"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    __table_args__ = (UniqueConstraint("resume_id", "revision"),)


class VacancyRow(RecordColumns, Base):
    __tablename__ = "vacancies"


class AnalysisRow(RecordColumns, Base):
    __tablename__ = "analyses"
    cache_key: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("resume_versions.id"), index=True)
    vacancy_id: Mapped[str] = mapped_column(ForeignKey("vacancies.id"), index=True)


class ApplicationRow(RecordColumns, Base):
    __tablename__ = "applications"
    version_id: Mapped[str] = mapped_column(ForeignKey("resume_versions.id"), index=True)
    vacancy_id: Mapped[str] = mapped_column(ForeignKey("vacancies.id"), index=True)


class EventRow(RecordColumns, Base):
    __tablename__ = "application_events"
    application_id: Mapped[str] = mapped_column(ForeignKey("applications.id"), index=True)


TABLES = {
    "resumes": ResumeRow,
    "versions": VersionRow,
    "vacancies": VacancyRow,
    "analyses": AnalysisRow,
    "applications": ApplicationRow,
    "events": EventRow,
}


def build_engine(url: str):
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False, "timeout": 30}
        if url.startswith("sqlite")
        else {},
        pool_pre_ping=True,
    )
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def setup_sqlite(connection, _):
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA foreign_keys=ON")

    return engine


engine = build_engine(settings.database_url)
SessionFactory = sessionmaker(engine, expire_on_commit=False)


def timestamp():
    return datetime.now(UTC).isoformat()


RECORD_TYPES = {
    ResumeRow: Resume,
    VersionRow: ResumeVersion,
    VacancyRow: Vacancy,
    AnalysisRow: Analysis,
    ApplicationRow: Application,
    EventRow: ApplicationEvent,
}


def record_from_row(row):
    from copy import deepcopy

    return RECORD_TYPES[type(row)](
        row.id, row.owner_id, deepcopy(row.data), row.created_at, row.updated_at, row.row_revision
    )


class SQLRepository:
    def __init__(self, session):
        self.session = session

    def get(self, kind, record_id, owner_id):
        cls = TABLES[kind]
        row = self.session.scalar(select(cls).where(cls.id == record_id, cls.owner_id == owner_id))
        return record_from_row(row) if row else None

    def list(self, kind, owner_id):
        cls = TABLES[kind]
        return [
            record_from_row(r)
            for r in self.session.scalars(
                select(cls).where(cls.owner_id == owner_id).order_by(cls.created_at.desc(), cls.id)
            )
        ]

    def add(self, kind, owner_id, data, record_id=None):
        now = timestamp()
        extra = {}
        if kind == "versions":
            extra = {"resume_id": data["resume_id"], "revision": data["revision"]}
        if kind == "analyses":
            extra = {
                "status": data["status"],
                "cache_key": data.get("cache_key"),
                "version_id": data["version_id"],
                "vacancy_id": data["vacancy_id"],
            }
        if kind == "applications":
            extra = {"version_id": data["version_id"], "vacancy_id": data["vacancy_id"]}
        if kind == "events":
            extra = {"application_id": data["application_id"]}
        row = TABLES[kind](
            id=record_id or str(uuid4()),
            owner_id=owner_id,
            data=data,
            created_at=now,
            updated_at=now,
            **extra,
        )
        self.session.add(row)
        from sqlalchemy.exc import IntegrityError

        try:
            self.session.flush()
        except IntegrityError as exc:
            self.session.rollback()
            raise RevisionConflict("Конфликт сохранения. Обновите страницу.") from exc
        return record_from_row(row)

    def save(self, kind, record):
        cls = TABLES[kind]
        if kind == "versions":
            raise RevisionConflict("Сохранённые версии неизменяемы")
        values = {
            "data": record.data,
            "updated_at": timestamp(),
            "row_revision": record.row_revision + 1,
        }
        if kind == "analyses":
            values.update(status=record.data["status"], cache_key=record.data.get("cache_key"))
        result = self.session.execute(
            update(cls)
            .where(
                cls.id == record.id,
                cls.owner_id == record.owner_id,
                cls.row_revision == record.row_revision,
            )
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            self.session.rollback()
            raise RevisionConflict("Запись уже изменена. Обновите страницу.")
        record.row_revision += 1
        record.updated_at = values["updated_at"]
        self.session.expire_all()

    def remove(self, kind, record_id, owner_id):
        cls = TABLES[kind]
        row = self.session.scalar(select(cls).where(cls.id == record_id, cls.owner_id == owner_id))
        if row:
            self.session.delete(row)


class SQLUnitOfWork:
    def __init__(self, session):
        self.session = session
        self.records = SQLRepository(session)
        self.users = SQLUserRepository(session)
        for kind in TABLES:
            setattr(self, kind, BoundSQLRepository(self.records, kind))

    def commit(self):
        from sqlalchemy.exc import IntegrityError

        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise RevisionConflict(
                "Конфликт сохранения. Обновите страницу и повторите действие."
            ) from exc


class BoundSQLRepository:
    """One repository per aggregate; table selection stays inside persistence."""

    def __init__(self, records, kind):
        self.records, self.kind = records, kind

    def get(self, record_id, owner_id):
        return self.records.get(self.kind, record_id, owner_id)

    def list(self, owner_id):
        return self.records.list(self.kind, owner_id)

    def add(self, owner_id, data, record_id=None):
        return self.records.add(self.kind, owner_id, data, record_id)

    def save(self, record):
        return self.records.save(self.kind, record)

    def remove(self, record_id, owner_id):
        return self.records.remove(self.kind, record_id, owner_id)


class SQLUserRepository:
    def __init__(self, session):
        self.session = session

    def get(self, user_id):
        row = self.session.get(UserRow, user_id)
        return (
            User(
                row.id,
                row.email,
                row.name,
                row.password_hash,
                row.hh_agreement_at,
                row.hh_agreement_version,
            )
            if row
            else None
        )

    def by_email(self, email):
        row = self.session.scalar(select(UserRow).where(UserRow.email == email))
        return self.get(row.id) if row else None

    def add(self, user):
        self.session.add(
            UserRow(
                id=user.id,
                email=user.email,
                name=user.name,
                password_hash=user.password_hash,
                hh_agreement_at=user.hh_agreement_at,
                hh_agreement_version=user.hh_agreement_version,
            )
        )

    def save(self, user):
        self.session.execute(
            update(UserRow)
            .where(UserRow.id == user.id)
            .values(
                name=user.name,
                hh_agreement_at=user.hh_agreement_at,
                hh_agreement_version=user.hh_agreement_version,
            )
        )

    def remove(self, user_id):
        for cls in reversed(list(TABLES.values())):
            self.session.execute(delete(cls).where(cls.owner_id == user_id))
        self.session.execute(delete(AIUsageRow).where(AIUsageRow.owner_id == user_id))
        self.session.execute(delete(UserRow).where(UserRow.id == user_id))
