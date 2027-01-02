"""Plan a grounded visual storyboard from the source PDFs and text blocks."""

from pathlib import Path

from doc2video import llm
from doc2video.models import Document
from doc2video.stages import ingest
from doc2video.ui import UI

OUTPUT = "storyboard.json"
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def run(run_dir: Path, ui: UI) -> None:
    document = Document.model_validate_json(
        (run_dir / ingest.OUTPUT).read_text(encoding="utf-8")
    )
    pdf_paths = sorted(
        p
        for p in (run_dir / ingest.SOURCE_DIR).iterdir()
        if p.is_file() and p.suffix.lower() == ".pdf"
    )
    system_prompt = (PROMPTS_DIR / "plan.txt").read_text(encoding="utf-8")
    with ui.progress("PLAN", "planning storyboard"):
        storyboard = llm.plan_storyboard(pdf_paths, document, system_prompt)
    (run_dir / OUTPUT).write_text(
        storyboard.model_dump_json(indent=2), encoding="utf-8"
    )
    ui.info("PLAN", "scenes", len(storyboard.scenes))
