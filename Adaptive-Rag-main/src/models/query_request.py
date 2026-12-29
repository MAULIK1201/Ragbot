"""
Query request model.
"""

from pydantic import BaseModel, Field, field_validator


class QueryRequest(BaseModel):
    """Request model for RAG queries."""

    query: str = Field(min_length=1, max_length=10000)
    session_id: str = Field(min_length=1, max_length=512)
    provider: str | None = Field(default=None, max_length=32)
    model: str | None = Field(default=None, max_length=256)

    @field_validator("query", "session_id", "provider", "model")
    @classmethod
    def strip_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value
