"""Stub: keep only scenes whose quotes all appear in the blocks they cite."""

from pathlib import Path

from doc2video.models import Document, Storyboard
from doc2video.stages import ingest, plan
from doc2video.ui import UI

OUTPUT = "verified.json"


def run(run_dir: Path, ui: UI) -> None:
    document = Document.model_validate_json(
        (run_dir / ingest.OUTPUT).read_text(encoding="utf-8")
    )
    storyboard = Storyboard.model_validate_json(
        (run_dir / plan.OUTPUT).read_text(encoding="utf-8")
    )
    blocks = {block.id: block.text for block in document.blocks}
    supported = []
    for scene in storyboard.scenes:
        if all(claim.quote in blocks.get(claim.block_id, "") for claim in scene.claims):
            supported.append(scene)
        else:
            ui.warn("VERIFY", "unsupported", f"scene {scene.id}")
    (run_dir / OUTPUT).write_text(
        Storyboard(scenes=supported).model_dump_json(indent=2), encoding="utf-8"
    )
    ui.info(
        "VERIFY",
        "supported scenes",
        f"{len(supported)}/{len(storyboard.scenes)}",
        style="green",
    )
