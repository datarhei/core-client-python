from pydantic import BaseModel

from .media_event_file import MediaEventFile


class MediaEvent(BaseModel):
    """
    {
        "action": "string",
        "name": "string",
        "names": ["string"],
        "files": [{"name": "string", "ts": 0}],
        "ts": int
    }
    """

    action: str | None = None
    name: str | None = None
    names: list[str] | None = None
    files: list[MediaEventFile] | None = None
    ts: int | None = None
