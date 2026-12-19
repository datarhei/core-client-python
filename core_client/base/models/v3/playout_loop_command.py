from typing import Literal

from pydantic import BaseModel, Field


class PlayoutLoopCommand(BaseModel):
    """Start or stop a playout loop. A timeout of zero leaves it running until stopped."""

    command: Literal["start", "stop"]
    timeout: int = Field(default=0, ge=0)
