from datetime import UTC, datetime

from app.application.common import UseCase, as_utc
from app.domain.entities import ApplicationStatus


class WorkspaceUseCases(UseCase):
    def dashboard(self, owner):
        applications = self.uow.applications.list(owner)
        now = datetime.now(UTC)
        upcoming = [
            a
            for a in applications
            if a.data.get("next_action_at") and as_utc(a.data["next_action_at"]) >= now
        ]
        return {
            "counts": {
                s.value: sum(a.data["status"] == s.value for a in applications)
                for s in ApplicationStatus
            },
            "total": len(applications),
            "resumes": len(self.list_records("resumes", owner)),
            "vacancies": len(self.uow.vacancies.list(owner)),
            "upcoming": sorted(upcoming, key=lambda a: as_utc(a.data["next_action_at"]))[:5],
        }

    def export_account(self, owner):
        return {
            kind: getattr(self.uow, kind).list(owner)
            for kind in ("resumes", "versions", "vacancies", "analyses", "applications", "events")
        }
