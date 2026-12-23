"""Provider execution, independent of HTTP and persistence frameworks."""

import time
from dataclasses import asdict

from app.application.ports import AnalysisProvider


class AnalyzeResume:
    def __init__(self, provider: AnalysisProvider):
        self.provider = provider

    def execute(self, resume_snapshot, vacancy_snapshot):
        started = time.monotonic()
        result = asdict(self.provider.analyze(resume_snapshot, vacancy_snapshot))
        result["elapsed_ms"] = round((time.monotonic() - started) * 1000)
        return result
