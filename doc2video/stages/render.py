"""Render the verified HyperFrames composition to MP4."""

from pathlib import Path

from doc2video import hyperframes
from doc2video.ui import UI

OUTPUT = "video.mp4"


def run(run_dir: Path, ui: UI) -> None:
    with ui.progress("RENDER", f"rendering {OUTPUT}"):
        hyperframes.render(run_dir, run_dir / OUTPUT)
