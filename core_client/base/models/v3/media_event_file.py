from pydantic import BaseModel


class MediaEventFile(BaseModel):
    """A file in a media list; ``ts`` is its modification time in Unix milliseconds."""

    name: str
    ts: int
