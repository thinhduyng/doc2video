from pydantic import BaseModel


class PipelineError(Exception):
    """A problem the user can fix, shown without a traceback."""


class Block(BaseModel):
    """A passage of one source file. IDs are unique across the whole run."""

    id: str
    source: str
    page: int
    text: str


class Document(BaseModel):
    """The blocks of every source file in the run."""

    blocks: list[Block]


class Claim(BaseModel):
    """A statement in the video, backed by an exact quote from one block."""

    text: str
    block_id: str
    quote: str


class Scene(BaseModel):
    id: int
    idea: str
    visual: str
    narration: str = ""
    claims: list[Claim]
    seconds: float | None = None
    audio: str | None = None


class Storyboard(BaseModel):
    language: str = "en"
    scenes: list[Scene]
