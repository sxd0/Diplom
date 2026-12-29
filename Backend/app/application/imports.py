from app.application.common import UseCase
from app.domain.entities import DomainError


class ImportsUseCases(UseCase):
    def import_document(self, filename, data):
        from app.domain.entities import PayloadTooLarge

        if len(data) > 5_000_000:
            raise PayloadTooLarge("Максимальный размер файла — 5 МБ")
        try:
            text = self.extractor(filename, data)
        except Exception as exc:
            raise DomainError(
                "Не удалось прочитать документ. Используйте текстовый PDF, DOCX или TXT."
            ) from exc
        if not text.strip():
            raise DomainError("В документе нет текстового слоя. Вставьте текст вручную.")
        from app.domain.import_preview import resume_preview

        preview, warnings = resume_preview(text)
        return {
            "text": text,
            "note": "Проверьте извлечённый текст и заполните разделы резюме.",
            "preview": preview,
            "warnings": warnings,
        }
