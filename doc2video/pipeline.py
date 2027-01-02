import secrets
import shutil
from datetime import datetime
from pathlib import Path

from doc2video.models import PipelineError
from doc2video.stages import code, ingest, plan, render, verify, voice
from doc2video.ui import UI

RUNS_DIR = Path("runs")
SUPPORTED_SUFFIXES = frozenset({".pdf", ".txt", ".md"})

STAGES = {
    "ingest": ingest,
    "plan": plan,
    "verify": verify,
    "voice": voice,
    "code": code,
    "render": render,
}


def start(paths: list[Path], ui: UI) -> None:
    sources = _find_sources(paths)
    run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
    run_dir = RUNS_DIR / run_id
    source_dir = run_dir / ingest.SOURCE_DIR
    source_dir.mkdir(parents=True)
    for source in sources:
        shutil.copy(source, source_dir)

    ui.start(sources[0].name if len(sources) == 1 else f"{len(sources)} documents")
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


def _find_sources(paths: list[Path]) -> list[Path]:
    """Replace each folder with the supported documents directly inside it."""
    sources: list[Path] = []
    for path in paths:
        if path.is_dir():
            docs = sorted(
                p
                for p in path.iterdir()
                if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
            )
            if not docs:
                raise PipelineError(f"no PDF or text files in folder: {path}")
            sources += docs
        elif path.is_file():
            sources.append(path)
        else:
            raise PipelineError(f"not found: {path}")

    seen: dict[str, Path] = {}
    for source in sources:
        if source.name in seen:
            raise PipelineError(
                f"two documents share a name: {seen[source.name]} and {source}"
            )
        seen[source.name] = source
    return sources


def _run_stages(run_dir: Path, names: list[str], ui: UI) -> None:
    for name in names:
        (run_dir / STAGES[name].OUTPUT).unlink(missing_ok=True)
    for name in names:
        STAGES[name].run(run_dir, ui)
    ui.done(str(run_dir / render.OUTPUT))
