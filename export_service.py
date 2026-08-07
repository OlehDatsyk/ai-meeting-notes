"""
export_service.py
------------------
Generates downloadable export files (Markdown, PDF, TXT, JSON) for a
meeting's analysis and reports. PDF generation uses ReportLab so no
system-level dependencies (e.g. wkhtmltopdf) are required, keeping the
app fully self-contained and deployable to Render/Railway.
"""

import io
import json
from datetime import datetime
from typing import Dict

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, Table, TableStyle,
)


def meeting_to_dict(meeting) -> Dict:
    """Flatten a Meeting ORM object (with JSON-encoded text fields) into a
    plain dict, ready for JSON/Markdown/PDF export."""
    def _load(field):
        try:
            return json.loads(field) if field else []
        except (json.JSONDecodeError, TypeError):
            return []

    return {
        "id": meeting.id,
        "title": meeting.title,
        "source_filename": meeting.source_filename,
        "created_at": meeting.created_at.isoformat() if meeting.created_at else None,
        "statistics": {
            "word_count": meeting.word_count,
            "speaker_count": meeting.speaker_count,
            "reading_time_minutes": meeting.reading_time_minutes,
            "duration_minutes": meeting.duration_minutes,
        },
        "executive_summary": meeting.executive_summary,
        "meeting_overview": meeting.meeting_overview,
        "key_discussion_points": _load(meeting.key_discussion_points),
        "decisions": _load(meeting.decisions),
        "open_questions": _load(meeting.open_questions),
        "risks": _load(meeting.risks),
        "recommendations": _load(meeting.recommendations),
        "follow_up_tasks": _load(meeting.follow_up_tasks),
        "next_meeting_suggestions": _load(meeting.next_meeting_suggestions),
        "topics": _load(meeting.topics),
        "action_items": [
            {
                "task_description": ai.task_description,
                "assigned_to": ai.assigned_to,
                "priority": ai.priority,
                "estimated_deadline": ai.estimated_deadline,
                "status": ai.status,
            }
            for ai in meeting.action_items
        ],
    }


def to_json(meeting) -> bytes:
    data = meeting_to_dict(meeting)
    return json.dumps(data, indent=2).encode("utf-8")


def to_markdown(meeting) -> bytes:
    d = meeting_to_dict(meeting)
    lines = [f"# {d['title']}", ""]
    lines.append(f"*Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}*")
    if d["source_filename"]:
        lines.append(f"*Source file: {d['source_filename']}*")
    lines.append("")
    lines.append("## Meeting Statistics")
    stats = d["statistics"]
    lines.append(f"- Word Count: {stats['word_count']}")
    lines.append(f"- Speaker Count: {stats['speaker_count']}")
    lines.append(f"- Estimated Reading Time: {stats['reading_time_minutes']} min")
    if stats["duration_minutes"]:
        lines.append(f"- Meeting Duration: {stats['duration_minutes']} min")
    lines.append("")

    if d["executive_summary"]:
        lines += ["## Executive Summary", d["executive_summary"], ""]
    if d["meeting_overview"]:
        lines += ["## Meeting Overview", d["meeting_overview"], ""]

    def _section(title, items):
        out = [f"## {title}"]
        if items:
            out += [f"- {item}" for item in items]
        else:
            out.append("_None recorded._")
        out.append("")
        return out

    lines += _section("Key Discussion Points", d["key_discussion_points"])
    lines += _section("Decisions", d["decisions"])

    lines.append("## Action Items")
    if d["action_items"]:
        lines.append("| Task | Assigned To | Priority | Deadline | Status |")
        lines.append("|---|---|---|---|---|")
        for item in d["action_items"]:
            lines.append(
                f"| {item['task_description']} | {item['assigned_to'] or '-'} | "
                f"{item['priority']} | {item['estimated_deadline'] or '-'} | {item['status']} |"
            )
    else:
        lines.append("_No action items recorded._")
    lines.append("")

    lines += _section("Open Questions", d["open_questions"])
    lines += _section("Risks", d["risks"])
    lines += _section("Recommendations", d["recommendations"])
    lines += _section("Follow-up Tasks", d["follow_up_tasks"])
    lines += _section("Next Meeting Suggestions", d["next_meeting_suggestions"])
    lines += _section("Topics Covered", d["topics"])

    return "\n".join(lines).encode("utf-8")


def to_txt(meeting) -> bytes:
    md_bytes = to_markdown(meeting)
    text = md_bytes.decode("utf-8")
    # Strip the lightest markdown syntax for a cleaner plain-text file.
    text = text.replace("## ", "").replace("# ", "").replace("**", "")
    text = text.replace("|---|---|---|---|---|", "")
    return text.encode("utf-8")


def to_pdf(meeting) -> bytes:
    d = meeting_to_dict(meeting)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=LETTER,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], fontSize=20, spaceAfter=6)
    heading_style = ParagraphStyle("HeadingCustom", parent=styles["Heading2"], spaceBefore=14, spaceAfter=6,
                                    textColor=colors.HexColor("#4F46E5"))
    body_style = ParagraphStyle("BodyCustom", parent=styles["BodyText"], spaceAfter=6, leading=15)
    meta_style = ParagraphStyle("MetaCustom", parent=styles["Normal"], textColor=colors.grey, fontSize=9)

    story = [Paragraph(d["title"], title_style)]
    story.append(Paragraph(
        f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
        + (f" &middot; Source: {d['source_filename']}" if d["source_filename"] else ""),
        meta_style,
    ))
    story.append(Spacer(1, 12))

    stats = d["statistics"]
    stats_table_data = [
        ["Word Count", str(stats["word_count"])],
        ["Speaker Count", str(stats["speaker_count"])],
        ["Reading Time", f"{stats['reading_time_minutes']} min"],
        ["Duration", f"{stats['duration_minutes']} min" if stats["duration_minutes"] else "N/A"],
    ]
    stats_table = Table(stats_table_data, colWidths=[150, 150])
    stats_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F4F6")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(stats_table)
    story.append(Spacer(1, 12))

    if d["executive_summary"]:
        story.append(Paragraph("Executive Summary", heading_style))
        story.append(Paragraph(d["executive_summary"], body_style))

    if d["meeting_overview"]:
        story.append(Paragraph("Meeting Overview", heading_style))
        story.append(Paragraph(d["meeting_overview"], body_style))

    def _bullet_section(title, items):
        story.append(Paragraph(title, heading_style))
        if items:
            story.append(ListFlowable(
                [ListItem(Paragraph(item, body_style)) for item in items],
                bulletType="bullet",
            ))
        else:
            story.append(Paragraph("None recorded.", body_style))

    _bullet_section("Key Discussion Points", d["key_discussion_points"])
    _bullet_section("Decisions", d["decisions"])

    story.append(Paragraph("Action Items", heading_style))
    if d["action_items"]:
        table_data = [["Task", "Assigned To", "Priority", "Deadline", "Status"]]
        for item in d["action_items"]:
            table_data.append([
                Paragraph(item["task_description"], body_style),
                item["assigned_to"] or "-",
                item["priority"],
                item["estimated_deadline"] or "-",
                item["status"],
            ])
        action_table = Table(table_data, colWidths=[180, 90, 60, 70, 60])
        action_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(action_table)
    else:
        story.append(Paragraph("No action items recorded.", body_style))

    _bullet_section("Open Questions", d["open_questions"])
    _bullet_section("Risks", d["risks"])
    _bullet_section("Recommendations", d["recommendations"])
    _bullet_section("Follow-up Tasks", d["follow_up_tasks"])
    _bullet_section("Next Meeting Suggestions", d["next_meeting_suggestions"])

    doc.build(story)
    buffer.seek(0)
    return buffer.read()


EXPORTERS = {
    "json": (to_json, "application/json", "json"),
    "markdown": (to_markdown, "text/markdown", "md"),
    "txt": (to_txt, "text/plain", "txt"),
    "pdf": (to_pdf, "application/pdf", "pdf"),
}
