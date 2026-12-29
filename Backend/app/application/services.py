"""Compatibility facade; HTTP handlers delegate to cohesive application services."""

from app.application.analyses import AnalysesUseCases
from app.application.applications import ApplicationsUseCases
from app.application.common import UseCase
from app.application.imports import ImportsUseCases
from app.application.resumes import ResumesUseCases
from app.application.vacancies import VacanciesUseCases
from app.application.workspace import WorkspaceUseCases


class CareerService(UseCase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.resumes = ResumesUseCases(*args, **kwargs)
        self.analyses = AnalysesUseCases(*args, resumes=self.resumes, **kwargs)
        self.applications = ApplicationsUseCases(*args, **kwargs)
        self.vacancies = VacanciesUseCases(*args, **kwargs)
        self.workspace = WorkspaceUseCases(*args, **kwargs)
        self.imports = ImportsUseCases(*args, **kwargs)

    def create_resume(self, *args, **kwargs):
        return self.resumes.create_resume(*args, **kwargs)

    def revise_resume(self, *args, **kwargs):
        return self.resumes.revise_resume(*args, **kwargs)

    def rename_resume(self, *args, **kwargs):
        return self.resumes.rename_resume(*args, **kwargs)

    def delete_resume(self, *args, **kwargs):
        return self.resumes.delete_resume(*args, **kwargs)

    def resume_details(self, *args, **kwargs):
        return self.resumes.resume_details(*args, **kwargs)

    def export_version(self, *args, **kwargs):
        return self.resumes.export_version(*args, **kwargs)

    def enqueue_analysis(self, *args, **kwargs):
        return self.analyses.enqueue_analysis(*args, **kwargs)

    def apply_suggestions(self, *args, **kwargs):
        return self.analyses.apply_suggestions(*args, **kwargs)

    def create_application(self, *args, **kwargs):
        return self.applications.create_application(*args, **kwargs)

    def update_application(self, *args, **kwargs):
        return self.applications.update_application(*args, **kwargs)

    def events(self, *args, **kwargs):
        return self.applications.events(*args, **kwargs)

    def add_event(self, *args, **kwargs):
        return self.applications.add_event(*args, **kwargs)

    def export_application(self, *args, **kwargs):
        return self.applications.export_application(*args, **kwargs)

    def save_vacancy(self, *args, **kwargs):
        return self.vacancies.save_vacancy(*args, **kwargs)

    def preview_hh(self, *args, **kwargs):
        return self.vacancies.preview_hh(*args, **kwargs)

    def dashboard(self, *args, **kwargs):
        return self.workspace.dashboard(*args, **kwargs)

    def export_account(self, *args, **kwargs):
        return self.workspace.export_account(*args, **kwargs)

    def import_document(self, *args, **kwargs):
        return self.imports.import_document(*args, **kwargs)
