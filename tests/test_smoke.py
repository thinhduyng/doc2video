import json
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from typer.testing import CliRunner

from doc2video import llm
from doc2video.cli import app
from doc2video.models import Claim, Document, Scene, Storyboard

VALID_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0f172a; color: #f8fafc; font-family: sans-serif; overflow: hidden; }
  #root { width: 1920px; height: 1080px; position: relative; background: #0f172a; }
  h1 { position: absolute; left: 120px; top: 120px; font-size: 72px; color: #f8fafc; }
  svg { position: absolute; left: 120px; top: 260px; }
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="2" data-width="1920" data-height="1080">
  <h1 id="title">Grounded Explainer</h1>
  <svg width="600" height="200" viewBox="0 0 600 200">
    <rect id="bar" x="0" y="60" width="120" height="80" rx="12" fill="#38bdf8" />
  </svg>
</div>
<script src="./gsap.min.js"></script>
<script>
  const tl = gsap.timeline({ paused: true });
  tl.to("#bar", { attr: { width: 480 }, duration: 1.5, ease: "power2.out" }, 0);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
  tl.seek(0);
</script>
</body>
</html>
"""


def write_pdf(path: Path, pages: list[str]) -> None:
    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=612, height=792)
        if not text:
            continue
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        lines = text.splitlines()
        ops = ["BT", "/F1 12 Tf", "72 720 Td", "16 TL"]
        for index, line in enumerate(lines):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"({escaped}) Tj" if index == 0 else f"T* ({escaped}) Tj")
        ops.append("ET")
        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    with path.open("wb") as handle:
        writer.write(handle)


def _stub_plan_from_blocks(
    pdf_paths: list[Path], document: Document, system_prompt: str
) -> Storyboard:
    assert document.blocks
    assert system_prompt.strip()
    return Storyboard(
        scenes=[
            Scene(
                id=index,
                idea=f"Explain {block.source}",
                visual="Animated SVG bar chart highlighting the key finding.",
                claims=[
                    Claim(
                        text=f"Key claim from {block.source}",
                        block_id=block.id,
                        quote=block.text,
                    )
                ],
                seconds=2.0,
            )
            for index, block in enumerate(document.blocks, start=1)
        ]
    )


def test_files_and_folders_become_one_video(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(llm, "plan_storyboard", _stub_plan_from_blocks)
    monkeypatch.setattr(llm, "complete_html", lambda messages: VALID_HTML)

    (tmp_path / "papers").mkdir()
    write_pdf(tmp_path / "intro.pdf", ["Intro finding about transformers."])
    write_pdf(tmp_path / "papers" / "a.pdf", ["Paper A measures latency reduction."])
    write_pdf(tmp_path / "papers" / "B.PDF", ["Paper B compares memory footprint."])
    (tmp_path / "papers" / "notes.txt").write_text("Text note on quantization.")
    (tmp_path / "papers" / "summary.md").write_text("Markdown summary of results.")
    (tmp_path / "papers" / "figure.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    result = CliRunner().invoke(app, ["run", "--plain", "intro.pdf", "papers"])
    assert result.exit_code == 0, result.output

    [run_dir] = (tmp_path / "runs").iterdir()
    blocks = json.loads((run_dir / "document.json").read_text())["blocks"]
    sources = {block["id"]: block["source"] for block in blocks}
    scenes = json.loads((run_dir / "verified.json").read_text())["scenes"]
    cited = [sources[claim["block_id"]] for s in scenes for claim in s["claims"]]
    assert sorted(cited) == ["B.PDF", "a.pdf", "intro.pdf", "notes.txt", "summary.md"]
    video = run_dir / "video.mp4"
    assert video.is_file() and video.stat().st_size > 0


def test_text_file_only_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    seen_pdf_paths: list[list[Path]] = []

    def stub_plan(
        pdf_paths: list[Path], document: Document, system_prompt: str
    ) -> Storyboard:
        seen_pdf_paths.append(pdf_paths)
        return _stub_plan_from_blocks(pdf_paths, document, system_prompt)

    monkeypatch.setattr(llm, "plan_storyboard", stub_plan)
    monkeypatch.setattr(llm, "complete_html", lambda messages: VALID_HTML)

    (tmp_path / "notes.txt").write_text(
        "Sparse attention cuts memory from quadratic to linear.", encoding="utf-8"
    )

    result = CliRunner().invoke(app, ["run", "--plain", "notes.txt"])
    assert result.exit_code == 0, result.output
    assert seen_pdf_paths == [[]]

    [run_dir] = (tmp_path / "runs").iterdir()
    [block] = json.loads((run_dir / "document.json").read_text())["blocks"]
    assert block["source"] == "notes.txt"
    assert "Sparse attention" in block["text"]
    video = run_dir / "video.mp4"
    assert video.is_file() and video.stat().st_size > 0


def test_full_run_then_resume(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(llm, "plan_storyboard", _stub_plan_from_blocks)
    monkeypatch.setattr(llm, "complete_html", lambda messages: VALID_HTML)

    write_pdf(tmp_path / "paper.pdf", ["Attention layers scale quadratically with length."])
    cli = CliRunner()

    result = cli.invoke(app, ["run", "--plain", "paper.pdf"])
    assert result.exit_code == 0, result.output

    [run_dir] = (tmp_path / "runs").iterdir()
    [block] = json.loads((run_dir / "document.json").read_text())["blocks"]
    [scene] = json.loads((run_dir / "verified.json").read_text())["scenes"]
    [claim] = scene["claims"]
    assert claim["block_id"] == block["id"]
    assert claim["quote"] in block["text"]
    assert (run_dir / "index.html").is_file()
    assert (run_dir / "gsap.min.js").is_file()
    video = run_dir / "video.mp4"
    assert video.is_file() and video.stat().st_size > 0

    video.unlink()
    result = cli.invoke(
        app, ["run", "--plain", "--resume", run_dir.name, "--from", "render"]
    )
    assert result.exit_code == 0, result.output
    assert video.is_file() and video.stat().st_size > 0
    assert "INGEST" not in result.output


VALID_VI_HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #0f172a;
    color: #f8fafc;
    font-family: "Noto Sans", "DejaVu Sans", sans-serif;
    overflow: hidden;
  }
  #root { width: 1920px; height: 1080px; position: relative; background: #0f172a; }
  h1 { position: absolute; left: 120px; top: 120px; font-size: 64px; color: #f8fafc; }
  svg { position: absolute; left: 120px; top: 260px; }
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="2" data-width="1920" data-height="1080">
  <h1 id="title">Cơ chế tự chú ý thưa</h1>
  <svg width="700" height="220" viewBox="0 0 700 220">
    <rect id="bar" x="0" y="60" width="140" height="80" rx="12" fill="#38bdf8" />
    <text x="0" y="190" fill="#e2e8f0" font-size="32">Bộ nhớ tuyến tính</text>
  </svg>
</div>
<script src="./gsap.min.js"></script>
<script>
  const tl = gsap.timeline({ paused: true });
  tl.to("#bar", { attr: { width: 520 }, duration: 1.5, ease: "power2.out" }, 0);
  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
  tl.seek(0);
</script>
</body>
</html>
"""


def test_vietnamese_end_to_end_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source_text = "Cơ chế tự chú ý thưa giúp giảm bộ nhớ từ bậc hai xuống tuyến tính."
    narration = "Cơ chế tự chú ý thưa cắt giảm đáng kể bộ nhớ khi xử lý văn bản dài."
    seen_code_messages: list[list[dict[str, str]]] = []

    def stub_plan(
        pdf_paths: list[Path], document: Document, system_prompt: str
    ) -> Storyboard:
        [block] = document.blocks
        return Storyboard(
            language="vi",
            scenes=[
                Scene(
                    id=1,
                    idea="Giảm bộ nhớ bằng cơ chế tự chú ý thưa",
                    visual="Biểu đồ thanh SVG so sánh bộ nhớ bậc hai và tuyến tính.",
                    narration=narration,
                    claims=[
                        Claim(
                            text="Cơ chế tự chú ý thưa giảm bộ nhớ xuống tuyến tính",
                            block_id=block.id,
                            quote=block.text,
                        )
                    ],
                    seconds=2.0,
                )
            ],
        )

    def stub_complete_html(messages: list[dict[str, str]]) -> str:
        seen_code_messages.append(messages)
        return VALID_VI_HTML

    monkeypatch.setattr(llm, "plan_storyboard", stub_plan)
    monkeypatch.setattr(llm, "complete_html", stub_complete_html)

    (tmp_path / "ghi_chu.txt").write_text(source_text, encoding="utf-8")

    result = CliRunner().invoke(app, ["run", "--plain", "ghi_chu.txt"])
    assert result.exit_code == 0, result.output

    [run_dir] = (tmp_path / "runs").iterdir()
    verified = Storyboard.model_validate_json(
        (run_dir / "verified.json").read_text(encoding="utf-8")
    )
    voiced = Storyboard.model_validate_json(
        (run_dir / "voiced.json").read_text(encoding="utf-8")
    )
    assert verified.language == "vi"
    assert verified.scenes[0].narration == narration
    assert voiced.language == "vi"
    assert voiced.scenes[0].narration == narration
    assert voiced.scenes[0].audio is None
    assert "Language: vi" in seen_code_messages[0][1]["content"]
    html = (run_dir / "index.html").read_text(encoding="utf-8")
    assert '<html lang="vi">' in html
    assert "Cơ chế tự chú ý thưa" in html
    video = run_dir / "video.mp4"
    assert video.is_file() and video.stat().st_size > 0
