from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from doc2video import pipeline
from doc2video.ui import UI

app = typer.Typer(
    add_completion=False, rich_markup_mode=None, pretty_exceptions_enable=False
)

Stage = StrEnum("Stage", list(pipeline.STAGES))


@app.callback()
def main() -> None:
    """Turn a document into a short video grounded in that document."""


@app.command()
def run(
    source: Annotated[Path | None, typer.Argument(help="Document to convert.")] = None,
    resume: Annotated[str | None, typer.Option(help="ID of a run to restart.")] = None,
    from_stage: Annotated[
        Stage | None, typer.Option("--from", help="Stage to restart from.")
    ] = None,
    plain: Annotated[
        bool, typer.Option("--plain", help="No banner, colors or animation.")
    ] = False,
) -> None:
    """Run every stage on SOURCE, or restart a run with --resume and --from."""
    ui = UI(plain)
    ui.banner()
    try:
        if source and not resume and not from_stage:
            pipeline.start(source, ui)
        elif resume and from_stage and not source:
            pipeline.resume(resume, from_stage.value, ui)
        else:
            raise pipeline.PipelineError(
                "give either a document, or both --resume <id> and --from <stage>"
            )
    except pipeline.PipelineError as error:
        ui.error(str(error))
        raise typer.Exit(1) from error
