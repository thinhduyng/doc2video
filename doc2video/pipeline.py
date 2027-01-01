import secrets
import shutil
from datetime import datetime
from pathlib import Path

from doc2video.stages import code, ingest, plan, render, verify, voice
from doc2video.ui import UI

RUNS_DIR = Path("runs")

STAGES = {
    "ingest": ingest,
    "plan": plan,
    "verify": verify,
    "voice": voice,
    "code": code,
    "render": render,
}


class PipelineError(Exception):
    """A problem the user can fix, shown without a traceback."""


def start(source: Path, ui: UI) -> None:
    if not source.is_file():
        raise PipelineError(f"file not found: {source}")
    run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
    run_dir = RUNS_DIR / run_id
    source_dir = run_dir / ingest.SOURCE_DIR
    source_dir.mkdir(parents=True)
    shutil.copy(source, source_dir)

    ui.start(source.name)
    ui.info("INFO", "run", run_id)
    _run_stages(run_dir, list(STAGES), ui)


def resume(run_id: str, stage: str, ui: UI) -> None:
    run_dir = RUNS_DIR / run_id
    if not (run_dir / ingest.SOURCE_DIR).is_dir():
        raise PipelineError(f"run not found: {run_dir}")
    names = list(STAGES)
    first = names.index(stage)
    if first > 0:
        previous = names[first - 1]
        if not (run_dir / STAGES[previous].OUTPUT).is_file():
            raise PipelineError(
                f"cannot start from {stage}: {previous} has not finished in this run"
            )

    ui.start(f"resume {run_id}")
    ui.info("INFO", "from", stage)
    _run_stages(run_dir, names[first:], ui)


def _run_stages(run_dir: Path, names: list[str], ui: UI) -> None:
    for name in names:
        (run_dir / STAGES[name].OUTPUT).unlink(missing_ok=True)
    for name in names:
        STAGES[name].run(run_dir, ui)
    ui.done(str(run_dir / render.OUTPUT))
