# doc2video

Turns a document into a short video grounded in that document.

This is a skeleton. Every stage is a stub that writes placeholder output.

```sh
uv sync
uv run doc2video run paper.pdf
uv run doc2video run --resume <id> --from <stage>
uv run pytest
```

The stages run in this order: `ingest`, `plan`, `verify`, `voice`, `code`, `render`.
Each run keeps its files in `runs/<id>/`, under the directory you run the command from.
Add `--plain` to turn off the banner, colors and animation.
