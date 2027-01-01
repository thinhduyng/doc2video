"""Stub: split the source document into blocks."""

from pathlib import Path

from doc2video.models import Block, Document
from doc2video.ui import UI

SOURCE_DIR = "source"
OUTPUT = "document.json"


def run(run_dir: Path, ui: UI) -> None:
    [source] = (run_dir / SOURCE_DIR).iterdir()
    block = Block(id="b1", page=1, text=f"Placeholder text for {source.name}.")
    document = Document(source=source.name, blocks=[block])
    (run_dir / OUTPUT).write_text(document.model_dump_json(indent=2), encoding="utf-8")
    ui.info("INGEST", "blocks", len(document.blocks))
