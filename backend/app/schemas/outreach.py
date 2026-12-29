"""Request and response shapes for the four generation endpoints.

Pydantic checks every incoming JSON body against these classes. If a field is
missing, too long or of the wrong type, FastAPI answers 422 automatically and
our code never runs.
"""
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class OutreachType(str, Enum):
    """The four generation modes. The value is what we store in MongoDB."""

    COLD_EMAIL = "cold_email"
    FOLLOW_UP = "follow_up"
    LINKEDIN_MESSAGE = "linkedin_message"
    NETWORKING_MESSAGE = "networking_message"


class Tone(str, Enum):
    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    FORMAL = "formal"
    ENTHUSIASTIC = "enthusiastic"
    CONCISE = "concise"


class OutreachRequestBase(BaseModel):
    """Fields shared by all four modes."""

    # Strip spaces around strings and reject fields we do not know about.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    recipient_name: str = Field(min_length=1, max_length=100, examples=["Priya Sharma"])
    recipient_role: str | None = Field(default=None, max_length=100, examples=["Engineering Manager"])
    recipient_company: str | None = Field(default=None, max_length=100, examples=["Razorpay"])
    sender_name: str = Field(min_length=1, max_length=100, examples=["Arjun Mehta"])
    sender_background: str | None = Field(
        default=None, max_length=1000,
        examples=["Final-year B.Tech CSE student at VIT Vellore"],
    )
    purpose: str = Field(
        min_length=5, max_length=500,
        examples=["Ask about backend internship openings for summer 2027"],
    )
    relevant_experience: str | None = Field(
        default=None, max_length=1000,
        examples=["Built a FastAPI + MongoDB app; interned at a fintech startup for 3 months"],
    )
    tone: Tone = Tone.PROFESSIONAL
    additional_context: str | None = Field(default=None, max_length=1000)
    # Optional ID the browser creates per click so a double-click is not billed twice.
    client_request_id: str | None = Field(
        default=None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"
    )


class ColdEmailRequest(OutreachRequestBase):
    """Cold email: first contact with someone who does not know the sender."""


class FollowUpRequest(OutreachRequestBase):
    """Follow-up: the sender already wrote once and got no reply (yet)."""

    previous_message_summary: str = Field(
        min_length=5, max_length=1000,
        examples=["Emailed on 2 Dec asking about backend internships; shared my GitHub"],
    )
    days_since_last_contact: int | None = Field(default=None, ge=1, le=365, examples=[7])
    new_information: str | None = Field(
        default=None, max_length=500,
        examples=["I have since deployed the project and added automated tests"],
    )


class LinkedInMessageRequest(OutreachRequestBase):
    """LinkedIn connection note: very short (200 characters on free accounts)."""


class NetworkingMessageRequest(OutreachRequestBase):
    """Networking / introduction message: advice, an intro, or meeting after an event."""

    connection_context: str | None = Field(
        default=None, max_length=500,
        examples=["We met at the PyCon India 2026 booth on 14 Dec"],
    )


class TokenUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class GenerationResponse(BaseModel):
    """What every /generate/... endpoint returns."""

    record_id: str | None
    saved: bool
    duplicate: bool = False
    outreach_type: OutreachType
    subject: str | None
    content: str
    model: str
    prompt_version: str
    usage: TokenUsage
    warnings: list[str]
    created_at: datetime
