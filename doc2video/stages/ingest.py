"""Stub: split the source files into blocks."""

from pathlib import Path

from doc2video.models import Block, Document
from doc2video.ui import UI

SOURCE_DIR = "source"
OUTPUT = "document.json"


def run(run_dir: Path, ui: UI) -> None:
    blocks = []
    for number, source in enumerate(sorted((run_dir / SOURCE_DIR).iterdir()), start=1):
        text = f"Placeholder text for {source.name}."
        blocks.append(Block(id=f"b{number}", source=source.name, page=1, text=text))
        ui.info("INGEST", "document", source.name)
    document = Document(blocks=blocks)
    (run_dir / OUTPUT).write_text(document.model_dump_json(indent=2), encoding="utf-8")
    ui.info("INGEST", "blocks", len(blocks))
