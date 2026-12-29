from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=128)


class Registration(Credentials):
    hh_agreement_accepted: bool = False
    name: str = Field(min_length=2, max_length=150)


class Fact(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[\w-]+$")
    title: str = Field(min_length=1, max_length=200)
    organization: str = Field(default="", max_length=200)
    period: str = Field(default="", max_length=100)
    description: str = Field(min_length=1, max_length=4000)


class ResumeContent(BaseModel):
    name: str = Field(default="", max_length=150)
    role: str = Field(default="", max_length=150)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=60)
    city: str = Field(default="", max_length=120)
    summary: str = Field(default="", max_length=4000)
    skills: list[str] = Field(default_factory=list, max_length=80)
    facts: list[Fact] = Field(default_factory=list, max_length=25)
    education: str = Field(default="", max_length=3000)

    @field_validator("skills")
    @classmethod
    def valid_skills(cls, values):
        if any(len(v) > 100 for v in values):
            raise ValueError("Название навыка не должно превышать 100 символов")
        return list(dict.fromkeys(v.strip() for v in values if v.strip()))

    @model_validator(mode="after")
    def unique_facts(self):
        if len({f.id for f in self.facts}) != len(self.facts):
            raise ValueError("Идентификаторы записей опыта должны быть уникальными")
        return self


class ResumeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    content: ResumeContent


class ResumeUpdate(BaseModel):
    content: ResumeContent
    label: str = Field(default="Редактирование", min_length=1, max_length=150)
    expected_revision: int = Field(ge=1)


class VacancyInput(BaseModel):
    source: Literal["manual", "hh_api"] = "manual"
    preview_token: str | None = Field(default=None, max_length=3000)
    company: str = Field(min_length=1, max_length=150)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=20, max_length=14000)
    url: str = Field(default="", max_length=2000)
    salary: str = Field(default="", max_length=150)
    location: str = Field(default="", max_length=150)

    @field_validator("url")
    @classmethod
    def safe_url(cls, value):
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("Ссылка должна начинаться с http:// или https://")
        return value


class VacancyUpdate(VacancyInput):
    expected_revision: int = Field(ge=1)


class HHPreviewInput(BaseModel):
    source: str = Field(min_length=1, max_length=2000)


class AnalysisCreate(BaseModel):
    external_processing_consent: bool = False
    version_id: str
    vacancy_id: str


class ApplySuggestions(BaseModel):
    suggestion_ids: list[str] = Field(min_length=1, max_length=20)
    expected_revision: int = Field(ge=1)


class ApplicationCreate(BaseModel):
    vacancy_id: str
    version_id: str
    note: str = Field(default="", max_length=5000)


class ApplicationUpdate(BaseModel):
    expected_revision: int = Field(ge=1)
    status: Literal["saved", "applied", "interview", "offer", "rejected", "archived"] | None = None
    note: str | None = Field(default=None, max_length=5000)
    next_action_at: datetime | None = None


class EventCreate(BaseModel):
    text: str = Field(min_length=1, max_length=3000)


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=150)


class ResumeRename(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    expected_revision: int | None = Field(default=None, ge=1)


class HHAgreementInput(BaseModel):
    accepted: Literal[True]
