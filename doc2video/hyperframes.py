"""Subprocess boundary for HyperFrames check, render, and local GSAP."""

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from doc2video.models import PipelineError

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCAL_HYPERFRAMES = REPO_ROOT / "node_modules" / ".bin" / "hyperframes"
LOCAL_GSAP = REPO_ROOT / "node_modules" / "gsap" / "dist" / "gsap.min.js"
CHECK_SECTIONS = ("lint", "runtime", "layout", "motion", "contrast", "craft")


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    errors: list[str]


def _hyperframes_bin() -> str:
    return str(LOCAL_HYPERFRAMES) if LOCAL_HYPERFRAMES.is_file() else "hyperframes"


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["HYPERFRAMES_CHROME_SANDBOX"] = "0"
    return env


def copy_gsap(run_dir: Path) -> Path:
    if not LOCAL_GSAP.is_file():
        raise PipelineError(f"local GSAP not found at {LOCAL_GSAP}")
    dest = run_dir / "gsap.min.js"
    shutil.copyfile(LOCAL_GSAP, dest)
    return dest


def _format_finding(section: str, finding: dict[str, object]) -> str:
    code = finding.get("code")
    header = f"[{section}/{code}]" if code else f"[{section}]"
    message = str(finding.get("message") or finding)
    details: list[str] = []
    if selector := finding.get("selector"):
        details.append(f"selector={selector}")
    if (time_val := finding.get("time")) is not None:
        details.append(f"t={time_val}s")
    if fix_hint := finding.get("fixHint"):
        details.append(f"hint: {fix_hint}")
    suffix = f" ({'; '.join(details)})" if details else ""
    return f"{header} {message}{suffix}"


def check(run_dir: Path) -> CheckResult:
    cmd = [_hyperframes_bin(), "check", str(run_dir), "--json", "--no-cache"]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=_subprocess_env(),
            check=False,
        )
    except OSError as error:
        raise PipelineError(f"failed to run hyperframes check: {error}") from error

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as error:
        detail = proc.stderr.strip() or proc.stdout.strip() or str(error)
        raise PipelineError(
            f"hyperframes check did not return valid JSON (exit {proc.returncode}): {detail}"
        ) from error

    ok = bool(data.get("ok"))
    errors: list[str] = []
    for section in CHECK_SECTIONS:
        block = data.get(section)
        if not isinstance(block, dict):
            continue
        for finding in block.get("findings") or []:
            if isinstance(finding, dict) and finding.get("severity") == "error":
                errors.append(_format_finding(section, finding))

    if not ok and not errors:
        fallback = proc.stderr.strip() or f"hyperframes check failed (exit {proc.returncode})"
        errors.append(fallback)

    return CheckResult(ok=ok, errors=errors)


def render(run_dir: Path, output_path: Path) -> None:
    cmd = [_hyperframes_bin(), "render", str(run_dir), "-o", str(output_path)]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=_subprocess_env(),
            check=False,
        )
    except OSError as error:
        raise PipelineError(f"failed to run hyperframes render: {error}") from error

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        raise PipelineError(f"hyperframes render failed: {detail}")
