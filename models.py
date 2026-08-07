"""
models.py
---------
SQLAlchemy ORM models for the AI Meeting Notes application.

Tables
------
Meeting        - one row per uploaded/pasted meeting transcript
ActionItem     - one row per action item extracted from a meeting
Report         - generated report variants (short, detailed, minutes, email...)
UserPreference - simple key/value settings store
"""

import datetime
import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import relationship

from database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(String, primary_key=True, default=_uuid)
    title = Column(String, nullable=False, default="Untitled Meeting")
    raw_transcript = Column(Text, nullable=False)
    source_filename = Column(String, nullable=True)

    # Statistics
    word_count = Column(Integer, default=0)
    speaker_count = Column(Integer, default=0)
    reading_time_minutes = Column(Integer, default=0)
    duration_minutes = Column(Integer, nullable=True)

    # AI analysis (stored as JSON-encoded text for portability across DBs)
    executive_summary = Column(Text, nullable=True)
    meeting_overview = Column(Text, nullable=True)
    key_discussion_points = Column(Text, nullable=True)  # JSON list
    decisions = Column(Text, nullable=True)               # JSON list
    open_questions = Column(Text, nullable=True)           # JSON list
    risks = Column(Text, nullable=True)                    # JSON list
    recommendations = Column(Text, nullable=True)          # JSON list
    follow_up_tasks = Column(Text, nullable=True)          # JSON list
    next_meeting_suggestions = Column(Text, nullable=True) # JSON list
    topics = Column(Text, nullable=True)                   # JSON list

    status = Column(String, default="pending")  # pending | analyzed | failed

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    action_items = relationship("ActionItem", back_populates="meeting", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="meeting", cascade="all, delete-orphan")


class ActionItem(Base):
    __tablename__ = "action_items"

    id = Column(String, primary_key=True, default=_uuid)
    meeting_id = Column(String, ForeignKey("meetings.id"), nullable=False)

    task_description = Column(Text, nullable=False)
    assigned_to = Column(String, nullable=True)
    priority = Column(String, default="Medium")  # Low | Medium | High | Critical
    estimated_deadline = Column(String, nullable=True)
    status = Column(String, default="Pending")   # Pending | In Progress | Done

    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    meeting = relationship("Meeting", back_populates="action_items")


class Report(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, default=_uuid)
    meeting_id = Column(String, ForeignKey("meetings.id"), nullable=False)

    report_type = Column(String, nullable=False)  # short_summary, detailed_summary, executive_report,
                                                    # meeting_minutes, follow_up_email, slack_update,
                                                    # markdown_report
    content = Column(Text, nullable=False)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    meeting = relationship("Meeting", back_populates="reports")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    key = Column(String, primary_key=True)
    value = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
