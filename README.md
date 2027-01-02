# doc2video

Turns one or more PDF or text documents into a short, silent explainer video (MP4) grounded in exact quotes from those documents.

```sh
uv sync
npm install
cp .env.example .env
# set your provider API key and DOC2VIDEO_TEXT_MODEL / DOC2VIDEO_MULTIMODAL_MODEL in .env
# map pipeline roles ("plan", "code") to "text" or "multimodal" in doc2video.toml
uv run doc2video run paper.pdf
uv run doc2video run intro.pdf papers/
uv run doc2video run --resume <id> --from <stage>
uv run pytest
```

Several documents make one video. A folder adds the `.pdf`, `.txt`, and `.md` files directly inside it, not in its
subfolders. Two documents in one run cannot share a file name.

The stages run in this order: `ingest`, `plan`, `verify`, `voice`, `code`, `render`.
Each run keeps its files in `runs/<id>/`, under the directory you run the command from.
Add `--plain` to turn off the banner, colors and animation.
