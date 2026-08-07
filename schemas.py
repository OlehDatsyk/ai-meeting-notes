"""
schemas.py
----------
Pydantic models used for request validation and response serialization
across the REST API.
"""

from typing import List, Optional, Annotated
from datetime import datetime, timezone

from pydantic import BaseModel, Field, PlainSerializer


def _serialize_as_utc(dt: datetime) -> str:
    """Serialize a datetime as an ISO 8601 string with an explicit UTC offset.

    Every datetime stored in this app (Meeting.created_at, Report.created_at,
    etc.) is written with datetime.utcnow() - a "naive" datetime with no
    tzinfo, but which represents a UTC instant. SQLite also has no native
    timezone-aware storage, so even a tz-aware datetime comes back out of the
    database naive again.

    Pydantic's default JSON encoding of a naive datetime omits any timezone
    marker (e.g. "2026-08-05T18:37:57.262"). A browser's `new Date(...)`
    parses an ISO string with no timezone marker as *local* time, not UTC -
    so for anyone not in UTC+0, every timestamp is silently shifted by their
    UTC offset. In the UK during British Summer Time (UTC+1), this makes a
    meeting created seconds ago read as "1 hour ago" - every single time,
    regardless of when it was actually created.

    Explicitly attaching UTC tzinfo before serializing produces an ISO string
    with a "+00:00" offset, which every JS Date parser interprets correctly
    as an absolute instant, independent of the browser's local timezone.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


UTCDateTime = Annotated[datetime, PlainSerializer(_serialize_as_utc, return_type=str)]


# ---------------------------------------------------------------------------
# Action Items
# ---------------------------------------------------------------------------
class ActionItemOut(BaseModel):
    id: str
    task_description: str
    assigned_to: Optional[str] = None
    priority: str
    estimated_deadline: Optional[str] = None
    status: str

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Meetings
# ---------------------------------------------------------------------------
class MeetingCreate(BaseModel):
    title: Optional[str] = Field(default="Untitled Meeting")
    transcript: str


class MeetingSummary(BaseModel):
    id: str
    title: str
    status: str
    word_count: int
    speaker_count: int
    reading_time_minutes: int
    created_at: UTCDateTime

    class Config:
        from_attributes = True


class MeetingDetail(BaseModel):
    id: str
    title: str
    raw_transcript: str
    source_filename: Optional[str] = None
    word_count: int
    speaker_count: int
    reading_time_minutes: int
    duration_minutes: Optional[int] = None

    executive_summary: Optional[str] = None
    meeting_overview: Optional[str] = None
    key_discussion_points: List[str] = []
    decisions: List[str] = []
    open_questions: List[str] = []
    risks: List[str] = []
    recommendations: List[str] = []
    follow_up_tasks: List[str] = []
    next_meeting_suggestions: List[str] = []
    topics: List[str] = []

    status: str
    created_at: UTCDateTime
    updated_at: UTCDateTime

    action_items: List[ActionItemOut] = []

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
class ReportGenerateRequest(BaseModel):
    report_type: str = Field(
        description=(
            "One of: short_summary, detailed_summary, executive_report, "
            "meeting_minutes, follow_up_email, slack_update, markdown_report"
        )
    )


class ReportOut(BaseModel):
    id: str
    meeting_id: str
    report_type: str
    content: str
    created_at: UTCDateTime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
class PreferenceUpdate(BaseModel):
    key: str
    value: str


class PreferenceOut(BaseModel):
    key: str
    value: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    version: str
    ai_configured: bool


class MessageResponse(BaseModel):
    message: str
