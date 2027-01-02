"""Extract text blocks from each source document."""

import unicodedata
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from doc2video.models import Block, Document, PipelineError
from doc2video.ui import UI

SOURCE_DIR = "source"
OUTPUT = "document.json"


def _extract_pdf_pages(source: Path) -> list[tuple[int, str]]:
    try:
        reader = PdfReader(source)
        pages: list[tuple[int, str]] = []
        for page_num, page in enumerate(reader.pages, start=1):
            text = unicodedata.normalize("NFC", page.extract_text() or "").strip()
            if text:
                pages.append((page_num, text))
        return pages
    except (PyPdfError, OSError) as error:
        raise PipelineError(f"failed to read PDF {source.name}: {error}") from error


def run(run_dir: Path, ui: UI) -> None:
    blocks: list[Block] = []
    for source in sorted((run_dir / SOURCE_DIR).iterdir()):
        if not source.is_file():
            continue
        ui.info("INGEST", "document", source.name)
        if source.suffix.lower() == ".pdf":
            pages = _extract_pdf_pages(source)
            if not pages:
                ui.warn("INGEST", "empty", source.name)
                continue
            for page_num, text in pages:
                blocks.append(
                    Block(
                        id=f"b{len(blocks) + 1}",
                        source=source.name,
                        page=page_num,
                        text=text,
                    )
                )
        else:
            try:
                text = unicodedata.normalize(
                    "NFC", source.read_text(encoding="utf-8")
                ).strip()
            except (UnicodeDecodeError, OSError) as error:
                raise PipelineError(
                    f"failed to read text file {source.name}: {error}"
                ) from error
            if not text:
                ui.warn("INGEST", "empty", source.name)
                continue
            blocks.append(
                Block(id=f"b{len(blocks) + 1}", source=source.name, page=1, text=text)
            )

    if not blocks:
        raise PipelineError("no extractable text found in source documents")

    document = Document(blocks=blocks)
    (run_dir / OUTPUT).write_text(document.model_dump_json(indent=2), encoding="utf-8")
    ui.info("INGEST", "blocks", len(blocks))
