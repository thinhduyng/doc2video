from pydantic import BaseModel


class Block(BaseModel):
    id: str
    page: int
    text: str


class Document(BaseModel):
    source: str
    blocks: list[Block]


class Claim(BaseModel):
    """A statement in the video, backed by an exact quote from one block."""

    text: str
    block_id: str
    quote: str


class Scene(BaseModel):
    id: int
    narration: str
    claims: list[Claim]
    seconds: float | None = None


class Storyboard(BaseModel):
    scenes: list[Scene]
