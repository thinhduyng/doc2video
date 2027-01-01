"""Stub: set a placeholder duration on each scene. No audio is made yet."""

from pathlib import Path

from doc2video.models import Storyboard
from doc2video.stages import verify
from doc2video.ui import UI

OUTPUT = "voiced.json"
PLACEHOLDER_SECONDS = 1.0


def run(run_dir: Path, ui: UI) -> None:
    storyboard = Storyboard.model_validate_json(
        (run_dir / verify.OUTPUT).read_text(encoding="utf-8")
    )
    for scene in storyboard.scenes:
        scene.seconds = PLACEHOLDER_SECONDS
    (run_dir / OUTPUT).write_text(
        storyboard.model_dump_json(indent=2), encoding="utf-8"
    )
    ui.info("VOICE", "placeholder clips", len(storyboard.scenes))
