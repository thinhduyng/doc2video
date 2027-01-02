"""Assign default timing to each scene. No audio is generated yet."""

from pathlib import Path

from doc2video.models import Storyboard
from doc2video.stages import verify
from doc2video.ui import UI

OUTPUT = "voiced.json"
DEFAULT_SCENE_SECONDS = 5.0


def run(run_dir: Path, ui: UI) -> None:
    storyboard = Storyboard.model_validate_json(
        (run_dir / verify.OUTPUT).read_text(encoding="utf-8")
    )
    for scene in storyboard.scenes:
        if scene.seconds is None:
            scene.seconds = DEFAULT_SCENE_SECONDS
    (run_dir / OUTPUT).write_text(
        storyboard.model_dump_json(indent=2), encoding="utf-8"
    )
    total = sum(scene.seconds or 0.0 for scene in storyboard.scenes)
    ui.info("VOICE", "scenes", f"{len(storyboard.scenes)} ({total:.1f}s)")
