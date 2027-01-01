import json

from typer.testing import CliRunner

from doc2video.cli import app


def test_full_run_then_resume(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "paper.pdf").write_bytes(b"dummy")
    cli = CliRunner()

    result = cli.invoke(app, ["run", "paper.pdf"])
    assert result.exit_code == 0, result.output

    [run_dir] = (tmp_path / "runs").iterdir()
    [block] = json.loads((run_dir / "document.json").read_text())["blocks"]
    [scene] = json.loads((run_dir / "verified.json").read_text())["scenes"]
    [claim] = scene["claims"]
    assert claim["block_id"] == block["id"]
    assert claim["quote"] in block["text"]
    video = run_dir / "video.txt"
    assert "scene_1" in video.read_text()

    video.unlink()
    result = cli.invoke(app, ["run", "--resume", run_dir.name, "--from", "render"])
    assert result.exit_code == 0, result.output
    assert "scene_1" in video.read_text()
    assert "INGEST" not in result.output
