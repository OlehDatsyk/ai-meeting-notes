"""
app.py
------
Main FastAPI application entrypoint for AI Meeting Notes.

Run locally with:
    uvicorn app:app --reload

Run in production (Render/Railway) with:
    uvicorn app:app --host 0.0.0.0 --port $PORT
"""

import json
import logging
import os
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from sqlalchemy import or_
from sqlalchemy.orm import Session
from dotenv import load_dotenv

# Load .env BEFORE importing local modules. ai_service (and any future module)
# may read environment variables like OPENAI_API_KEY at import time, so the
# environment must already be populated before those imports run - otherwise
# the key gets permanently cached as None for the life of the process even
# though the .env file is correct.
load_dotenv()

import ai_service
import export_service
import meeting_analyzer
from database import init_db, get_db
from models import Meeting, ActionItem, Report, UserPreference
import schemas

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("ai_meeting_notes")

APP_VERSION = "1.0.0"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = FastAPI(
    title="AI Meeting Notes",
    description="AI-powered meeting transcript analysis, summaries and reports.",
    version=APP_VERSION,
)

allowed_origins = os.getenv("ALLOWED_ORIGINS", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allowed_origins == "*" else allowed_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


def _from_json_filter(value):
    """Jinja2 filter: parse a JSON-encoded text column into a Python list."""
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


templates.env.filters["from_json"] = _from_json_filter


@app.on_event("startup")
def on_startup():
    init_db()
    logger.info("Database initialized. AI configured: %s", ai_service.is_configured())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _json_list(value) -> List[str]:
    try:
        return json.loads(value) if value else []
    except (json.JSONDecodeError, TypeError):
        return []


def _meeting_to_detail_dict(meeting: Meeting) -> dict:
    return {
        "id": meeting.id,
        "title": meeting.title,
        "raw_transcript": meeting.raw_transcript,
        "source_filename": meeting.source_filename,
        "word_count": meeting.word_count,
        "speaker_count": meeting.speaker_count,
        "reading_time_minutes": meeting.reading_time_minutes,
        "duration_minutes": meeting.duration_minutes,
        "executive_summary": meeting.executive_summary,
        "meeting_overview": meeting.meeting_overview,
        "key_discussion_points": _json_list(meeting.key_discussion_points),
        "decisions": _json_list(meeting.decisions),
        "open_questions": _json_list(meeting.open_questions),
        "risks": _json_list(meeting.risks),
        "recommendations": _json_list(meeting.recommendations),
        "follow_up_tasks": _json_list(meeting.follow_up_tasks),
        "next_meeting_suggestions": _json_list(meeting.next_meeting_suggestions),
        "topics": _json_list(meeting.topics),
        "status": meeting.status,
        "created_at": meeting.created_at,
        "updated_at": meeting.updated_at,
        "action_items": meeting.action_items,
    }


def _get_meeting_or_404(db: Session, meeting_id: str) -> Meeting:
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail=f"Meeting '{meeting_id}' not found.")
    return meeting


def _apply_analysis_to_meeting(db: Session, meeting: Meeting, analysis: dict) -> None:
    meeting.title = analysis.get("title") or meeting.title
    meeting.executive_summary = analysis.get("executive_summary", "")
    meeting.meeting_overview = analysis.get("meeting_overview", "")
    meeting.key_discussion_points = json.dumps(analysis.get("key_discussion_points", []))
    meeting.decisions = json.dumps(analysis.get("decisions", []))
    meeting.open_questions = json.dumps(analysis.get("open_questions", []))
    meeting.risks = json.dumps(analysis.get("risks", []))
    meeting.recommendations = json.dumps(analysis.get("recommendations", []))
    meeting.follow_up_tasks = json.dumps(analysis.get("follow_up_tasks", []))
    meeting.next_meeting_suggestions = json.dumps(analysis.get("next_meeting_suggestions", []))
    meeting.status = "analyzed"
    meeting.updated_at = datetime.utcnow()

    # Replace existing action items with freshly generated ones.
    db.query(ActionItem).filter(ActionItem.meeting_id == meeting.id).delete()
    for item in analysis.get("action_items", []):
        db.add(ActionItem(
            meeting_id=meeting.id,
            task_description=item["task_description"],
            assigned_to=item.get("assigned_to"),
            priority=item.get("priority") or "Medium",
            estimated_deadline=item.get("estimated_deadline"),
            status="Pending",
        ))
    db.commit()


# ---------------------------------------------------------------------------
# Page routes (server-rendered HTML via Jinja2)
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def landing_page(request: Request):
    return templates.TemplateResponse("landing.html", {"request": request, "ai_configured": ai_service.is_configured()})


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def dashboard_page(request: Request, db: Session = Depends(get_db)):
    total_meetings = db.query(Meeting).count()
    analyzed = db.query(Meeting).filter(Meeting.status == "analyzed").count()
    pending_actions = db.query(ActionItem).filter(ActionItem.status != "Done").count()
    recent = db.query(Meeting).order_by(Meeting.created_at.desc()).limit(6).all()
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "total_meetings": total_meetings,
        "analyzed": analyzed,
        "pending_actions": pending_actions,
        "recent": recent,
        "ai_configured": ai_service.is_configured(),
    })


@app.get("/new-meeting", response_class=HTMLResponse, include_in_schema=False)
def new_meeting_page(request: Request):
    return templates.TemplateResponse("new_meeting.html", {"request": request, "ai_configured": ai_service.is_configured()})


@app.get("/history", response_class=HTMLResponse, include_in_schema=False)
def history_page(request: Request):
    return templates.TemplateResponse("history.html", {"request": request, "ai_configured": ai_service.is_configured()})


@app.get("/meeting/{meeting_id}", response_class=HTMLResponse, include_in_schema=False)
def meeting_detail_page(meeting_id: str, request: Request, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return templates.TemplateResponse("report_detail.html", {
        "request": request, "meeting": meeting, "ai_configured": ai_service.is_configured(),
    })


@app.get("/settings", response_class=HTMLResponse, include_in_schema=False)
def settings_page(request: Request):
    return templates.TemplateResponse("settings.html", {"request": request, "ai_configured": ai_service.is_configured()})


@app.get("/about", response_class=HTMLResponse, include_in_schema=False)
def about_page(request: Request):
    return templates.TemplateResponse("about.html", {"request": request, "ai_configured": ai_service.is_configured()})


# ---------------------------------------------------------------------------
# API: Health
# ---------------------------------------------------------------------------
@app.get("/api/health", response_model=schemas.HealthResponse, tags=["System"])
def health_check():
    return {"status": "ok", "version": APP_VERSION, "ai_configured": ai_service.is_configured()}


# ---------------------------------------------------------------------------
# API: Meetings - create / upload
# ---------------------------------------------------------------------------
@app.post("/api/meetings", response_model=schemas.MeetingDetail, tags=["Meetings"], status_code=201)
def create_meeting_from_text(payload: schemas.MeetingCreate, db: Session = Depends(get_db)):
    transcript = payload.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Transcript cannot be empty.")

    stats = meeting_analyzer.compute_statistics(transcript)
    duration = meeting_analyzer.estimate_duration_minutes(transcript)

    meeting = Meeting(
        title=payload.title or "Untitled Meeting",
        raw_transcript=transcript,
        word_count=stats["word_count"],
        speaker_count=stats["speaker_count"],
        reading_time_minutes=stats["reading_time_minutes"],
        duration_minutes=duration,
        topics=json.dumps(stats["topics"]),
        status="pending",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return _meeting_to_detail_dict(meeting)


@app.post("/api/meetings/upload", response_model=schemas.MeetingDetail, tags=["Meetings"], status_code=201)
async def upload_meeting_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        transcript = meeting_analyzer.extract_text_from_upload(file.filename, content)
    except meeting_analyzer.UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except meeting_analyzer.FileTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc))
    except Exception as exc:
        logger.exception("Failed to parse uploaded file")
        raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}")

    transcript = transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="No readable text found in the uploaded file.")

    stats = meeting_analyzer.compute_statistics(transcript)
    duration = meeting_analyzer.estimate_duration_minutes(transcript)

    meeting = Meeting(
        title=title or os.path.splitext(file.filename)[0][:120] or "Untitled Meeting",
        raw_transcript=transcript,
        source_filename=file.filename,
        word_count=stats["word_count"],
        speaker_count=stats["speaker_count"],
        reading_time_minutes=stats["reading_time_minutes"],
        duration_minutes=duration,
        topics=json.dumps(stats["topics"]),
        status="pending",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return _meeting_to_detail_dict(meeting)


# ---------------------------------------------------------------------------
# API: Meetings - analyze
# ---------------------------------------------------------------------------
@app.post("/api/meetings/{meeting_id}/analyze", response_model=schemas.MeetingDetail, tags=["Meetings"])
def analyze_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = _get_meeting_or_404(db, meeting_id)

    if not ai_service.is_configured():
        raise HTTPException(
            status_code=503,
            detail="AI analysis is not configured. Set OPENAI_API_KEY in your environment.",
        )

    try:
        analysis = ai_service.analyze_transcript(meeting.raw_transcript)
    except Exception as exc:
        logger.exception("AI analysis failed for meeting %s", meeting_id)
        meeting.status = "failed"
        db.commit()
        raise HTTPException(status_code=502, detail=f"AI analysis failed: {exc}")

    _apply_analysis_to_meeting(db, meeting, analysis)
    db.refresh(meeting)
    return _meeting_to_detail_dict(meeting)


@app.post("/api/meetings/{meeting_id}/rewrite-summary", tags=["Meetings"])
def rewrite_summary(meeting_id: str, instruction: str = Form(...), db: Session = Depends(get_db)):
    meeting = _get_meeting_or_404(db, meeting_id)
    if not ai_service.is_configured():
        raise HTTPException(status_code=503, detail="AI is not configured.")
    if not meeting.executive_summary:
        raise HTTPException(status_code=400, detail="Meeting has not been analyzed yet.")

    try:
        new_summary = ai_service.rewrite_summary(meeting.executive_summary, instruction)
    except Exception as exc:
        logger.exception("Rewrite failed")
        raise HTTPException(status_code=502, detail=f"Rewrite failed: {exc}")

    meeting.executive_summary = new_summary
    meeting.updated_at = datetime.utcnow()
    db.commit()
    return {"executive_summary": new_summary}


# ---------------------------------------------------------------------------
# API: Meetings - list / search / detail / delete
# ---------------------------------------------------------------------------
@app.get("/api/meetings", response_model=List[schemas.MeetingSummary], tags=["Meetings"])
def list_meetings(
    q: Optional[str] = Query(None, description="Search by title, keyword, or topic"),
    date_from: Optional[str] = Query(None, description="ISO date, e.g. 2026-01-01"),
    date_to: Optional[str] = Query(None, description="ISO date, e.g. 2026-12-31"),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Meeting)

    if q:
        like = f"%{q}%"
        query = query.filter(or_(
            Meeting.title.ilike(like),
            Meeting.raw_transcript.ilike(like),
            Meeting.executive_summary.ilike(like),
            Meeting.topics.ilike(like),
        ))

    if status_filter:
        query = query.filter(Meeting.status == status_filter)

    if date_from:
        try:
            query = query.filter(Meeting.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            raise HTTPException(status_code=400, detail="date_from must be an ISO date (YYYY-MM-DD).")

    if date_to:
        try:
            query = query.filter(Meeting.created_at <= datetime.fromisoformat(date_to))
        except ValueError:
            raise HTTPException(status_code=400, detail="date_to must be an ISO date (YYYY-MM-DD).")

    meetings = query.order_by(Meeting.created_at.desc()).offset(offset).limit(limit).all()
    return meetings


@app.get("/api/meetings/{meeting_id}", response_model=schemas.MeetingDetail, tags=["Meetings"])
def get_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = _get_meeting_or_404(db, meeting_id)
    return _meeting_to_detail_dict(meeting)


@app.delete("/api/meetings/{meeting_id}", response_model=schemas.MessageResponse, tags=["Meetings"])
def delete_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = _get_meeting_or_404(db, meeting_id)
    db.delete(meeting)
    db.commit()
    return {"message": f"Meeting '{meeting_id}' deleted."}


# ---------------------------------------------------------------------------
# API: Action Items
# ---------------------------------------------------------------------------
@app.patch("/api/action-items/{item_id}", response_model=schemas.ActionItemOut, tags=["Action Items"])
def update_action_item(item_id: str, status_value: str = Form(...), db: Session = Depends(get_db)):
    item = db.query(ActionItem).filter(ActionItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Action item not found.")
    if status_value not in {"Pending", "In Progress", "Done"}:
        raise HTTPException(status_code=400, detail="status must be one of Pending, In Progress, Done.")
    item.status = status_value
    db.commit()
    db.refresh(item)
    return item


# ---------------------------------------------------------------------------
# API: Reports (smart features)
# ---------------------------------------------------------------------------
@app.post("/api/meetings/{meeting_id}/reports", response_model=schemas.ReportOut, tags=["Reports"], status_code=201)
def generate_report(meeting_id: str, payload: schemas.ReportGenerateRequest, db: Session = Depends(get_db)):
    meeting = _get_meeting_or_404(db, meeting_id)
    if not ai_service.is_configured():
        raise HTTPException(status_code=503, detail="AI is not configured.")

    existing_analysis = None
    if meeting.status == "analyzed":
        existing_analysis = _meeting_to_detail_dict(meeting)
        # Strip fields that either aren't useful context for report generation
        # or aren't JSON-serializable as-is (datetime objects, ORM rows).
        for field in ("action_items", "raw_transcript", "created_at", "updated_at"):
            existing_analysis.pop(field, None)

    try:
        content = ai_service.generate_report_variant(
            meeting.raw_transcript, existing_analysis, payload.report_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("Report generation failed")
        raise HTTPException(status_code=502, detail=f"Report generation failed: {exc}")

    report = Report(meeting_id=meeting.id, report_type=payload.report_type, content=content)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@app.get("/api/meetings/{meeting_id}/reports", response_model=List[schemas.ReportOut], tags=["Reports"])
def list_reports(meeting_id: str, db: Session = Depends(get_db)):
    _get_meeting_or_404(db, meeting_id)
    return db.query(Report).filter(Report.meeting_id == meeting_id).order_by(Report.created_at.desc()).all()


# ---------------------------------------------------------------------------
# API: Export
# ---------------------------------------------------------------------------
@app.get("/api/meetings/{meeting_id}/export/{export_format}", tags=["Export"])
def export_meeting(meeting_id: str, export_format: str, db: Session = Depends(get_db)):
    meeting = _get_meeting_or_404(db, meeting_id)

    if export_format not in export_service.EXPORTERS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported export format. Choose from: {', '.join(export_service.EXPORTERS)}",
        )

    exporter_fn, media_type, extension = export_service.EXPORTERS[export_format]
    try:
        file_bytes = exporter_fn(meeting)
    except Exception as exc:
        logger.exception("Export failed")
        raise HTTPException(status_code=500, detail=f"Export failed: {exc}")

    safe_title = "".join(c for c in meeting.title if c.isalnum() or c in " -_").strip() or "meeting"
    filename = f"{safe_title.replace(' ', '_')}.{extension}"

    return Response(
        content=file_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# API: Settings / User Preferences
# ---------------------------------------------------------------------------
@app.get("/api/settings", response_model=List[schemas.PreferenceOut], tags=["Settings"])
def get_settings(db: Session = Depends(get_db)):
    return db.query(UserPreference).all()


@app.post("/api/settings", response_model=schemas.PreferenceOut, tags=["Settings"])
def update_setting(payload: schemas.PreferenceUpdate, db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter(UserPreference.key == payload.key).first()
    if pref:
        pref.value = payload.value
        pref.updated_at = datetime.utcnow()
    else:
        pref = UserPreference(key=payload.key, value=payload.value)
        db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------
@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/"):
        return Response(
            content=json.dumps({"detail": exc.detail if hasattr(exc, "detail") else "Not found"}),
            media_type="application/json",
            status_code=404,
        )
    return templates.TemplateResponse("404.html", {"request": request}, status_code=404)


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 3002))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)
