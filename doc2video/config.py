"""Resolve pipeline roles to capability-typed LiteLLM models."""

import os
import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from doc2video.models import PipelineError

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_NAME = "doc2video.toml"


class ModelType(StrEnum):
    TEXT = "text"
    MULTIMODAL = "multimodal"


MODEL_ENV_VARS: dict[ModelType, str] = {
    ModelType.TEXT: "DOC2VIDEO_TEXT_MODEL",
    ModelType.MULTIMODAL: "DOC2VIDEO_MULTIMODAL_MODEL",
}

DEFAULT_MODELS: dict[ModelType, str] = {
    ModelType.TEXT: "gemini/gemini-2.5-flash",
    ModelType.MULTIMODAL: "gemini/gemini-2.5-flash",
}

DEFAULT_ROLES: dict[str, ModelType] = {
    "plan": ModelType.MULTIMODAL,
    "code": ModelType.TEXT,
}


@dataclass(frozen=True)
class ResolvedModel:
    type: ModelType
    model: str


def _find_config(config_path: Path | None = None) -> Path | None:
    if config_path is not None:
        return config_path
    cwd_config = Path.cwd() / CONFIG_NAME
    if cwd_config.is_file():
        return cwd_config
    repo_config = REPO_ROOT / CONFIG_NAME
    if repo_config.is_file():
        return repo_config
    return None


def load_role_types(config_path: Path | None = None) -> dict[str, ModelType]:
    roles = dict(DEFAULT_ROLES)
    path = _find_config(config_path)
    if path is None:
        return roles

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError) as error:
        raise PipelineError(f"failed to read {path}: {error}") from error

    raw_roles = data.get("roles", {})
    if not isinstance(raw_roles, dict):
        raise PipelineError(f"{path}: [roles] must be a table")

    for role, raw_type in raw_roles.items():
        if not isinstance(raw_type, str):
            raise PipelineError(
                f"{path}: role '{role}' must map to a model type string"
            )
        try:
            roles[role] = ModelType(raw_type)
        except ValueError as error:
            valid = ", ".join(t.value for t in ModelType)
            raise PipelineError(
                f"{path}: unknown model type '{raw_type}' for role '{role}' (expected one of: {valid})"
            ) from error
    return roles


def resolve_role(role: str, config_path: Path | None = None) -> ResolvedModel:
    roles = load_role_types(config_path)
    if role not in roles:
        raise PipelineError(f"unknown model role: {role}")
    model_type = roles[role]
    model = os.environ.get(MODEL_ENV_VARS[model_type]) or DEFAULT_MODELS[model_type]
    return ResolvedModel(type=model_type, model=model)
