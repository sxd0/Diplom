from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate


def register_font():
    if "CareerFont" in pdfmetrics.getRegisteredFontNames():
        return "CareerFont"
    paths = [
        Path(__file__).parent / "fonts/DejaVuSans.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for path in paths:
        if path.exists():
            pdfmetrics.registerFont(TTFont("CareerFont", str(path)))
            return "CareerFont"
    raise RuntimeError("Не найден шрифт с кириллицей. Установите fonts-dejavu-core.")


def sections(content):
    yield content.get("name", ""), 20
    yield content.get("role", ""), 13
    yield (
        " · ".join(filter(None, [content.get("email"), content.get("phone"), content.get("city")])),
        10,
    )
    yield "О себе", 13
    yield content.get("summary", ""), 10
    yield "Навыки", 13
    yield ", ".join(content.get("skills", [])), 10
    yield "Опыт и проекты", 13
    for fact in content.get("facts", []):
        yield fact["title"] + (" · " + fact["organization"] if fact.get("organization") else ""), 12
        yield fact.get("period", ""), 9
        yield fact["description"], 10
    if content.get("education"):
        yield "Образование", 13
        yield content["education"], 10


class ResumeExporter:
    def export(self, content: dict, format: str) -> bytes:
        out = BytesIO()
        if format == "docx":
            doc = Document()
            for text, size in sections(content):
                if text:
                    if size >= 13:
                        doc.add_heading(text, level=0 if size == 20 else 2)
                    else:
                        doc.add_paragraph(text)
            doc.save(out)
        else:
            font = register_font()
            doc = SimpleDocTemplate(
                out,
                leftMargin=22 * mm,
                rightMargin=22 * mm,
                topMargin=18 * mm,
                bottomMargin=18 * mm,
                title=content.get("name", "Resume"),
            )
            story = []
            for text, size in sections(content):
                if text:
                    style = ParagraphStyle(
                        "body",
                        fontName=font,
                        fontSize=size,
                        leading=size * 1.45,
                        spaceBefore=10 if size >= 13 else 2,
                        spaceAfter=5,
                        textColor=colors.HexColor("#182c3a"),
                    )
                    story.append(Paragraph(escape(text).replace("\n", "<br/>"), style))
            doc.build(story)
        return out.getvalue()


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        if len(reader.pages) > 30:
            raise ValueError("Документ должен содержать не более 30 страниц")
        return "\n".join(page.extract_text() or "" for page in reader.pages)[:50000]
    if name.endswith(".docx"):
        import zipfile

        with zipfile.ZipFile(BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > 30_000_000:
                raise ValueError("Слишком большой распакованный документ")
        return "\n".join(docx_blocks(Document(BytesIO(data))))[:50000]
    if name.endswith(".txt"):
        return data.decode("utf-8-sig")[:50000]
    raise ValueError("Поддерживаются PDF с текстовым слоем, DOCX и UTF-8 TXT")


def docx_blocks(container):
    """Walk paragraphs and nested tables in source order; merged cells once."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for block in container.iter_inner_content():
        if isinstance(block, Paragraph):
            yield block.text
        elif isinstance(block, Table):
            seen = set()
            for row in block.rows:
                for cell in row.cells:
                    if cell._tc not in seen:
                        seen.add(cell._tc)
                        yield from docx_blocks(cell)
