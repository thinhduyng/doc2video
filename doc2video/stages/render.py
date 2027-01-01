"""Stub: write a text file where the video will go."""

import ast
from pathlib import Path

from doc2video.stages import code
from doc2video.ui import UI

OUTPUT = "video.txt"


def run(run_dir: Path, ui: UI) -> None:
    module = ast.parse((run_dir / code.OUTPUT).read_text(encoding="utf-8"))
    names = [node.name for node in module.body if isinstance(node, ast.FunctionDef)]
    lines = ["Placeholder. No video was rendered."]
    for number, name in enumerate(names, start=1):
        with ui.progress("RENDER", f"scene {number}/{len(names)}"):
            lines.append(name)
    (run_dir / OUTPUT).write_text("\n".join(lines) + "\n", encoding="utf-8")
