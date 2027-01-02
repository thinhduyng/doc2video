"""Keep only scenes whose claims are backed by exact quotes in their cited blocks."""

import unicodedata
from pathlib import Path

from doc2video.models import Document, PipelineError, Scene, Storyboard
from doc2video.stages import ingest, plan
from doc2video.ui import UI

OUTPUT = "verified.json"


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def verify_storyboard(
    document: Document, storyboard: Storyboard
) -> tuple[list[Scene], list[Scene]]:
    blocks = {block.id: _normalize(block.text) for block in document.blocks}
    supported: list[Scene] = []
    dropped: list[Scene] = []
    for scene in storyboard.scenes:
        if not scene.claims:
            dropped.append(scene)
            continue
        ok = True
        for claim in scene.claims:
            quote = _normalize(claim.quote)
            block_text = blocks.get(claim.block_id)
            if not quote or block_text is None or quote not in block_text:
                ok = False
                break
        if ok:
            supported.append(scene)
        else:
            dropped.append(scene)
    return supported, dropped


def run(run_dir: Path, ui: UI) -> None:
    document = Document.model_validate_json(
        (run_dir / ingest.OUTPUT).read_text(encoding="utf-8")
    )
    storyboard = Storyboard.model_validate_json(
        (run_dir / plan.OUTPUT).read_text(encoding="utf-8")
    )
    supported, dropped = verify_storyboard(document, storyboard)
    for scene in dropped:
        ui.warn("VERIFY", "unsupported", f"scene {scene.id}")
    if not supported:
        raise PipelineError("no scenes survived quote verification")
    (run_dir / OUTPUT).write_text(
        Storyboard(language=storyboard.language, scenes=supported).model_dump_json(
            indent=2
        ),
        encoding="utf-8",
    )
    ui.info(
        "VERIFY",
        "supported scenes",
        f"{len(supported)}/{len(storyboard.scenes)}",
        style="green",
    )
