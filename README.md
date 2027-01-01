# doc2video

Turns one or more documents into a short video grounded in them.

This is a skeleton. Every stage is a stub that writes placeholder output.

```sh
uv sync
uv run doc2video run paper.pdf
uv run doc2video run intro.pdf papers/
uv run doc2video run --resume <id> --from <stage>
uv run pytest
```

Several documents make one video. A folder adds the PDFs directly inside it, not in its
subfolders. Two documents in one run cannot share a file name.

The stages run in this order: `ingest`, `plan`, `verify`, `voice`, `code`, `render`.
Each run keeps its files in `runs/<id>/`, under the directory you run the command from.
Add `--plain` to turn off the banner, colors and animation.
