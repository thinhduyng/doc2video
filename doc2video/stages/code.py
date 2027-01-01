"""Stub: write the scene code that render will run."""

from pathlib import Path

from doc2video.models import Storyboard
from doc2video.stages import voice
from doc2video.ui import UI

OUTPUT = "scenes.py"


def run(run_dir: Path, ui: UI) -> None:
    storyboard = Storyboard.model_validate_json(
        (run_dir / voice.OUTPUT).read_text(encoding="utf-8")
    )
    functions = [
        f"def scene_{scene.id}():\n    return {scene.narration!r}\n"
        for scene in storyboard.scenes
    ]
    (run_dir / OUTPUT).write_text("\n\n".join(functions), encoding="utf-8")
    ui.info("CODE", "scene functions", len(functions))
