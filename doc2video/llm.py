"""Thin boundary adapter for LiteLLM completions."""

import base64
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from doc2video.models import Document, PipelineError, Storyboard

load_dotenv()

DEFAULT_PLAN_MODEL = "gemini/gemini-2.5-flash"
_CODE_FENCE_RE = re.compile(r"^```(?:[a-zA-Z0-9_-]+)?\s*\n(.*?)\n```\s*$", re.DOTALL)


def _plan_model() -> str:
    return os.environ.get("DOC2VIDEO_PLAN_MODEL") or DEFAULT_PLAN_MODEL


def _code_model() -> str:
    return os.environ.get("DOC2VIDEO_CODE_MODEL") or _plan_model()


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    match = _CODE_FENCE_RE.match(stripped)
    return match.group(1).strip() if match else stripped


def _extract_content(response: object) -> str:
    try:
        content = response.choices[0].message.content  # type: ignore[attr-defined]
    except (AttributeError, IndexError, KeyError) as error:
        raise PipelineError(f"LLM returned an unexpected response: {error}") from error
    if not isinstance(content, str) or not content.strip():
        raise PipelineError("LLM returned empty content")
    return content


def _format_blocks(document: Document) -> str:
    parts = [
        f"[{block.id} | {block.source} p.{block.page}]\n{block.text}"
        for block in document.blocks
    ]
    return "\n\n".join(parts)


def plan_storyboard(
    pdf_paths: list[Path], document: Document, system_prompt: str
) -> Storyboard:
    """Call the multimodal planning model and parse its Storyboard JSON."""
    import litellm

    formatted_blocks = _format_blocks(document)
    if pdf_paths:
        user_content: str | list[dict[str, object]] = [
            {
                "type": "file",
                "file": {
                    "file_data": f"data:application/pdf;base64,{base64.b64encode(path.read_bytes()).decode('ascii')}",
                    "filename": path.name,
                },
            }
            for path in pdf_paths
        ]
        user_content.append({"type": "text", "text": formatted_blocks})
    else:
        user_content = formatted_blocks

    try:
        response = litellm.completion(
            model=_plan_model(),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            response_format=Storyboard,
        )
    except Exception as error:
        raise PipelineError(f"plan model failed: {error}") from error

    raw = _strip_code_fences(_extract_content(response))
    try:
        return Storyboard.model_validate_json(raw)
    except ValidationError as error:
        raise PipelineError(f"plan model returned invalid Storyboard JSON: {error}") from error


def complete_html(messages: list[dict[str, str]]) -> str:
    """Call the code model and return an HTML document string."""
    import litellm

    try:
        response = litellm.completion(
            model=_code_model(),
            messages=messages,
        )
    except Exception as error:
        raise PipelineError(f"code model failed: {error}") from error

    return _strip_code_fences(_extract_content(response))
