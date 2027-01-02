import sys
import types
import unicodedata

import pytest

from doc2video import config, llm
from doc2video.config import ModelType
from doc2video.models import Block, Claim, Document, PipelineError, Scene, Storyboard
from doc2video.stages import code, ingest, verify, voice
from doc2video.ui import UI
from tests.test_smoke import VALID_HTML, write_pdf


def test_ingest_extracts_multipage_pdf_and_skips_blank_pages(tmp_path):
    run_dir = tmp_path / "run"
    source_dir = run_dir / ingest.SOURCE_DIR
    source_dir.mkdir(parents=True)
    write_pdf(
        source_dir / "study.pdf",
        ["First page summary.", "", "Third page conclusion."],
    )
    (source_dir / "notes.txt").write_text("Plain text fallback.", encoding="utf-8")

    ingest.run(run_dir, UI(plain=True))

    doc = Document.model_validate_json((run_dir / ingest.OUTPUT).read_text())
    assert [(b.id, b.source, b.page) for b in doc.blocks] == [
        ("b1", "notes.txt", 1),
        ("b2", "study.pdf", 1),
        ("b3", "study.pdf", 3),
    ]
    assert "First page summary." in doc.blocks[1].text
    assert "Third page conclusion." in doc.blocks[2].text


def test_ingest_raises_when_no_extractable_text(tmp_path):
    run_dir = tmp_path / "run"
    source_dir = run_dir / ingest.SOURCE_DIR
    source_dir.mkdir(parents=True)
    write_pdf(source_dir / "blank.pdf", [""])

    with pytest.raises(PipelineError):
        ingest.run(run_dir, UI(plain=True))


def test_ingest_normalizes_nfd_vietnamese_to_nfc(tmp_path):
    run_dir = tmp_path / "run"
    source_dir = run_dir / ingest.SOURCE_DIR
    source_dir.mkdir(parents=True)
    nfc_text = "Cơ chế tự chú ý giúp mô hình xử lý tiếng Việt chính xác hơn."
    nfd_text = unicodedata.normalize("NFD", nfc_text)
    assert nfd_text != nfc_text
    (source_dir / "vi.txt").write_text(nfd_text, encoding="utf-8")

    ingest.run(run_dir, UI(plain=True))

    doc = Document.model_validate_json((run_dir / ingest.OUTPUT).read_text(encoding="utf-8"))
    assert len(doc.blocks) == 1
    assert doc.blocks[0].text == nfc_text
    assert unicodedata.is_normalized("NFC", doc.blocks[0].text)


def test_ingest_raises_on_invalid_utf8_text_file(tmp_path):
    run_dir = tmp_path / "run"
    source_dir = run_dir / ingest.SOURCE_DIR
    source_dir.mkdir(parents=True)
    (source_dir / "bad.txt").write_bytes(b"\xff\xfe\x00\x01")

    with pytest.raises(PipelineError):
        ingest.run(run_dir, UI(plain=True))


def test_verify_filters_scenes_and_normalizes_whitespace():
    doc = Document(
        blocks=[
            Block(
                id="b1",
                source="paper.pdf",
                page=1,
                text="Transformers\nreplace   recurrence\nwith self-attention.",
            )
        ]
    )
    storyboard = Storyboard(
        scenes=[
            Scene(
                id=1,
                idea="Valid across line breaks",
                visual="Diagram",
                claims=[
                    Claim(
                        text="Uses self-attention",
                        block_id="b1",
                        quote="Transformers replace recurrence with self-attention.",
                    )
                ],
            ),
            Scene(
                id=2,
                idea="Fabricated quote",
                visual="Diagram",
                claims=[
                    Claim(
                        text="Invented stat",
                        block_id="b1",
                        quote="Runs 100x faster on GPUs.",
                    )
                ],
            ),
            Scene(
                id=3,
                idea="No claims",
                visual="Diagram",
                claims=[],
            ),
            Scene(
                id=4,
                idea="Empty quote",
                visual="Diagram",
                claims=[Claim(text="Empty", block_id="b1", quote="   ")],
            ),
            Scene(
                id=5,
                idea="Unknown block",
                visual="Diagram",
                claims=[Claim(text="Missing", block_id="b99", quote="Transformers")],
            ),
        ]
    )

    supported, dropped = verify.verify_storyboard(doc, storyboard)
    assert [scene.id for scene in supported] == [1]
    assert [scene.id for scene in dropped] == [2, 3, 4, 5]


def test_verify_matches_nfc_quote_against_nfd_block_and_preserves_language(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    nfc_text = "Kiến trúc Transformer thay thế mạng hồi quy bằng cơ chế tự chú ý."
    nfd_text = unicodedata.normalize("NFD", nfc_text)
    narration = "Transformer thay thế mạng hồi quy bằng cơ chế tự chú ý."
    doc = Document(
        blocks=[Block(id="b1", source="bao_cao.pdf", page=1, text=nfd_text)]
    )
    sb = Storyboard(
        language="vi",
        scenes=[
            Scene(
                id=1,
                idea="Cơ chế tự chú ý trong Transformer",
                visual="Sơ đồ SVG minh họa kết nối chú ý giữa các từ.",
                narration=narration,
                claims=[
                    Claim(
                        text="Transformer dùng cơ chế tự chú ý",
                        block_id="b1",
                        quote=nfc_text,
                    )
                ],
            )
        ],
    )
    (run_dir / ingest.OUTPUT).write_text(doc.model_dump_json(), encoding="utf-8")
    (run_dir / "storyboard.json").write_text(sb.model_dump_json(), encoding="utf-8")

    verify.run(run_dir, UI(plain=True))

    verified = Storyboard.model_validate_json(
        (run_dir / verify.OUTPUT).read_text(encoding="utf-8")
    )
    assert verified.language == "vi"
    assert len(verified.scenes) == 1
    assert verified.scenes[0].narration == narration
    assert verified.scenes[0].audio is None


def test_verify_run_raises_when_all_scenes_dropped(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    doc = Document(blocks=[Block(id="b1", source="p.pdf", page=1, text="Real text.")])
    sb = Storyboard(
        scenes=[
            Scene(
                id=1,
                idea="Hallucinated",
                visual="Chart",
                claims=[Claim(text="Fake", block_id="b1", quote="Not in document")],
            )
        ]
    )
    (run_dir / ingest.OUTPUT).write_text(doc.model_dump_json())
    (run_dir / "storyboard.json").write_text(sb.model_dump_json())

    with pytest.raises(PipelineError):
        verify.run(run_dir, UI(plain=True))


def test_voice_sets_default_seconds_only_when_missing(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    sb = Storyboard(
        language="vi",
        scenes=[
            Scene(
                id=1,
                idea="Unset duration",
                visual="SVG",
                narration="Câu thuyết minh thứ nhất.",
                claims=[Claim(text="c", block_id="b1", quote="q")],
            ),
            Scene(
                id=2,
                idea="Preset duration",
                visual="SVG",
                narration="Câu thuyết minh thứ hai.",
                claims=[Claim(text="c", block_id="b1", quote="q")],
                seconds=3.5,
            ),
        ],
    )
    (run_dir / verify.OUTPUT).write_text(sb.model_dump_json(), encoding="utf-8")

    voice.run(run_dir, UI(plain=True))

    voiced = Storyboard.model_validate_json(
        (run_dir / voice.OUTPUT).read_text(encoding="utf-8")
    )
    assert voiced.language == "vi"
    assert [s.seconds for s in voiced.scenes] == [voice.DEFAULT_SCENE_SECONDS, 3.5]
    assert [s.narration for s in voiced.scenes] == [
        "Câu thuyết minh thứ nhất.",
        "Câu thuyết minh thứ hai.",
    ]
    assert all(s.audio is None for s in voiced.scenes)


def test_code_stage_fix_loop_with_real_hyperframes_check(tmp_path, monkeypatch):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    sb = Storyboard(
        scenes=[
            Scene(
                id=1,
                idea="Show scaling",
                visual="Animated bar",
                claims=[Claim(text="c", block_id="b1", quote="q")],
                seconds=2.0,
            )
        ]
    )
    (run_dir / voice.OUTPUT).write_text(sb.model_dump_json())

    broken_html = "<!DOCTYPE html><html><body><div id='root'>broken</div></body></html>"
    seen_messages: list[list[dict[str, str]]] = []

    def fake_complete_html(messages: list[dict[str, str]]) -> str:
        seen_messages.append([dict(m) for m in messages])
        return broken_html if len(seen_messages) == 1 else VALID_HTML

    monkeypatch.setattr(llm, "complete_html", fake_complete_html)

    code.run(run_dir, UI(plain=True))

    assert len(seen_messages) == 2
    fix_prompt = seen_messages[1][-1]["content"]
    assert "data-composition-id" in fix_prompt
    assert "__timelines" in fix_prompt
    assert (run_dir / "gsap.min.js").is_file()
    assert 'data-composition-id="main"' in (run_dir / code.OUTPUT).read_text()


def test_code_stage_raises_after_exhausting_fix_attempts(tmp_path, monkeypatch):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    sb = Storyboard(
        scenes=[
            Scene(
                id=1,
                idea="Always broken",
                visual="Broken",
                claims=[Claim(text="c", block_id="b1", quote="q")],
                seconds=2.0,
            )
        ]
    )
    (run_dir / voice.OUTPUT).write_text(sb.model_dump_json())

    calls = 0

    def always_broken(messages: list[dict[str, str]]) -> str:
        nonlocal calls
        calls += 1
        return "<!DOCTYPE html><html><body><div id='root'>broken</div></body></html>"

    monkeypatch.setattr(llm, "complete_html", always_broken)

    with pytest.raises(PipelineError):
        code.run(run_dir, UI(plain=True))

    assert calls == 1 + code.MAX_FIX_ATTEMPTS


def test_config_resolves_roles_to_capability_env_vars(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DOC2VIDEO_TEXT_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("DOC2VIDEO_MULTIMODAL_MODEL", "gemini/gemini-2.5-pro")

    plan_model = config.resolve_role("plan")
    code_model = config.resolve_role("code")
    assert plan_model == config.ResolvedModel(
        type=ModelType.MULTIMODAL, model="gemini/gemini-2.5-pro"
    )
    assert code_model == config.ResolvedModel(
        type=ModelType.TEXT, model="openai/gpt-4o-mini"
    )

    (tmp_path / "doc2video.toml").write_text('[roles]\nplan = "text"\n', encoding="utf-8")
    assert config.resolve_role("plan") == config.ResolvedModel(
        type=ModelType.TEXT, model="openai/gpt-4o-mini"
    )


def test_config_rejects_unknown_model_type(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "doc2video.toml").write_text(
        '[roles]\nplan = "audio"\n', encoding="utf-8"
    )

    with pytest.raises(PipelineError):
        config.resolve_role("plan")


def test_plan_storyboard_attaches_pdfs_only_for_multimodal_role(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DOC2VIDEO_TEXT_MODEL", "text-only-model")
    monkeypatch.setenv("DOC2VIDEO_MULTIMODAL_MODEL", "multimodal-model")

    pdf = tmp_path / "paper.pdf"
    write_pdf(pdf, ["Key finding."])
    doc = Document(blocks=[Block(id="b1", source="paper.pdf", page=1, text="Key finding.")])
    sb = Storyboard(
        scenes=[
            Scene(
                id=1,
                idea="Idea",
                visual="Diagram",
                claims=[Claim(text="c", block_id="b1", quote="Key finding.")],
            )
        ]
    )

    calls: list[dict[str, object]] = []

    def fake_completion(**kwargs):
        calls.append(kwargs)
        msg = types.SimpleNamespace(content=sb.model_dump_json())
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    monkeypatch.setitem(sys.modules, "litellm", types.SimpleNamespace(completion=fake_completion))

    llm.plan_storyboard([pdf], doc, "System prompt")
    assert calls[0]["model"] == "multimodal-model"
    assert isinstance(calls[0]["messages"][1]["content"], list)
    assert calls[0]["messages"][1]["content"][0]["type"] == "file"

    (tmp_path / "doc2video.toml").write_text('[roles]\nplan = "text"\n', encoding="utf-8")
    llm.plan_storyboard([pdf], doc, "System prompt")
    assert calls[1]["model"] == "text-only-model"
    assert isinstance(calls[1]["messages"][1]["content"], str)
