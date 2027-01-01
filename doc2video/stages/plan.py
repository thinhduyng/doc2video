"""Stub: turn the document into a storyboard, one scene per block."""

from pathlib import Path

from doc2video.models import Claim, Document, Scene, Storyboard
from doc2video.stages import ingest
from doc2video.ui import UI

OUTPUT = "storyboard.json"


def run(run_dir: Path, ui: UI) -> None:
    document = Document.model_validate_json(
        (run_dir / ingest.OUTPUT).read_text(encoding="utf-8")
    )
    scenes = [
        Scene(
            id=number,
            narration=block.text,
            claims=[Claim(text=block.text, block_id=block.id, quote=block.text)],
        )
        for number, block in enumerate(document.blocks, start=1)
    ]
    storyboard = Storyboard(scenes=scenes)
    (run_dir / OUTPUT).write_text(
        storyboard.model_dump_json(indent=2), encoding="utf-8"
    )
    ui.info("PLAN", "scenes", len(scenes))
