from pydantic import BaseModel, Field


class ProcessConfigIOCleanup(BaseModel):
    """
    {
        "max_file_age_seconds": 0,
        "max_files": 0,
        "filesystem": "mem",
        "pattern": "/foo_*.ts",
        "purge_on_delete": true
    }
    """

    max_file_age_seconds: int | None = 0
    max_files: int | None = 0
    pattern: str
    purge_on_delete: bool = True
    # Older Core versions and current responses use "filesystem:pattern" in pattern.
    filesystem: str | None = Field(default=None, pattern=r"^[^:]*$")
