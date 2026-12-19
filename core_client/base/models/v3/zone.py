from pydantic import BaseModel, Field


class ZoneResources(BaseModel):
    """Resource limits or usage reported for a zone."""

    cpu_usage: float = 0
    memory_mbytes: int = Field(default=0, ge=0)
    gpu_usage: float = 0
    gpu_encoder: float = 0
    gpu_decoder: float = 0
    gpu_memory_mbytes: int = Field(default=0, ge=0)


class Zone(BaseModel):
    """A zone and its resource limits. Updates can take the ID from the URL."""

    id: str = ""
    limits: ZoneResources = Field(default_factory=ZoneResources)


class ZoneInfo(Zone):
    """A zone with its current resource usage and process count."""

    usage: ZoneResources
    processes: int = Field(ge=0)
