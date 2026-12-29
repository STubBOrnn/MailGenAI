"""Shapes for reading and updating a user's generation history."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.outreach import OutreachType, TokenUsage


class HistoryItem(BaseModel):
    """One saved generation, as returned by the history endpoints."""

    record_id: str
    outreach_type: OutreachType
    recipient_name: str
    recipient_company: str | None
    subject: str | None
    content: str
    edited_content: str | None
    is_favorite: bool
    tone: str
    model: str
    prompt_version: str
    usage: TokenUsage
    warnings: list[str]
    created_at: datetime
    updated_at: datetime


class HistoryDetail(HistoryItem):
    """A single record, including every input the user typed."""

    input: dict[str, Any]


class HistoryPage(BaseModel):
    """One page of history plus the numbers needed to show 'Load more'."""

    items: list[HistoryItem]
    total: int
    limit: int
    skip: int
    has_more: bool


class HistoryUpdate(BaseModel):
    """PATCH body: send only the fields you want to change."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    is_favorite: bool | None = None
    edited_content: str | None = Field(default=None, max_length=5000)
