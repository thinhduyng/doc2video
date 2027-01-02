"""Generate and verify a self-contained HyperFrames HTML composition."""

from pathlib import Path

from doc2video import hyperframes, llm
from doc2video.models import PipelineError, Storyboard
from doc2video.stages import voice
from doc2video.ui import UI

OUTPUT = "index.html"
MAX_FIX_ATTEMPTS = 3
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def run(run_dir: Path, ui: UI) -> None:
    storyboard = Storyboard.model_validate_json(
        (run_dir / voice.OUTPUT).read_text(encoding="utf-8")
    )
    hyperframes.copy_gsap(run_dir)

    code_prompt = (PROMPTS_DIR / "code.txt").read_text(encoding="utf-8")
    fix_template = (PROMPTS_DIR / "fix.txt").read_text(encoding="utf-8")
    total_seconds = sum(scene.seconds or 0.0 for scene in storyboard.scenes)

    messages: list[dict[str, str]] = [
        {"role": "system", "content": code_prompt},
        {
            "role": "user",
            "content": (
                f"Language: {storyboard.language}\n"
                f"Total duration: {total_seconds:g}s\n\n"
                f"{storyboard.model_dump_json(indent=2)}"
            ),
        },
    ]

    output_path = run_dir / OUTPUT
    with ui.progress("CODE", "generating index.html"):
        html = llm.complete_html(messages)
    output_path.write_text(html, encoding="utf-8")

    with ui.progress("CODE", "checking index.html"):
        result = hyperframes.check(run_dir)

    for attempt in range(1, MAX_FIX_ATTEMPTS + 1):
        if result.ok:
            break
        ui.warn(
            "CODE",
            "check failed",
            f"attempt {attempt}/{MAX_FIX_ATTEMPTS} ({len(result.errors)} errors)",
        )
        error_list = "\n".join(f"- {err}" for err in result.errors)
        messages.append({"role": "assistant", "content": html})
        messages.append(
            {"role": "user", "content": fix_template.format(errors=error_list)}
        )
        with ui.progress("CODE", f"fixing index.html ({attempt}/{MAX_FIX_ATTEMPTS})"):
            html = llm.complete_html(messages)
        output_path.write_text(html, encoding="utf-8")
        with ui.progress("CODE", f"checking index.html ({attempt}/{MAX_FIX_ATTEMPTS})"):
            result = hyperframes.check(run_dir)

    if not result.ok:
        detail = "\n".join(result.errors)
        raise PipelineError(
            f"index.html failed hyperframes check after {MAX_FIX_ATTEMPTS} fix attempts:\n{detail}"
        )

    ui.info("CODE", "output", OUTPUT, style="green")
