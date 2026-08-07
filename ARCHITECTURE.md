# ARCHITECTURE.md

## System Overview

AI Meeting Notes is a monolithic, server-rendered web application. There is deliberately no
separate frontend build step (no React/Vue/webpack) - Jinja2 templates render HTML on the
server, and a small amount of vanilla JavaScript calls a REST API for anything dynamic. This
keeps the whole system in one deployable Python process, which is easy to run locally,
containerize, and deploy to platforms like Render and Railway.

```
┌─────────────────────────────────────────────────────────────────────┐
│ Browser                                                              │
│  - Jinja2-rendered HTML pages (dashboard, history, report detail...) │
│  - static/js/app.js: theme toggle, toast notifications, fetch()      │
│    wrapper (AppUtils.api) used by page-level <script> blocks         │
└───────────────────────────────┬──────────────────────────────────────┘
                                 │ HTTP (page loads + fetch() calls)
┌───────────────────────────────▼──────────────────────────────────────┐
│ FastAPI application (app.py)                                         │
│  ┌───────────────────────────┐   ┌────────────────────────────────┐ │
│  │ Page routes                │   │ REST API routes (/api/*)        │ │
│  │ GET /, /dashboard,          │   │ meetings, action-items,         │ │
│  │ /new-meeting, /history,     │   │ reports, export, settings,      │ │
│  │ /meeting/{id}, /settings,   │   │ health                          │ │
│  │ /about                      │   │                                  │ │
│  └──────────────┬──────────────┘   └───────────────┬──────────────────┘ │
│                 │ render templates                  │ call services      │
└─────────────────┼────────────────────────────────────┼────────────────────┘
                   │                                    │
     ┌─────────────▼─────────────┐      ┌───────────────▼────────────────┐
     │ templates/ (Jinja2)        │      │ Service layer                    │
     │ base.html + page templates │      │  meeting_analyzer.py (parsing,   │
     └─────────────────────────────┘      │     statistics)                  │
                                           │  ai_service.py (OpenAI calls)    │
                                           │  export_service.py (MD/PDF/TXT/  │
                                           │     JSON generation)             │
                                           └───────────────┬───────────────────┘
                                                            │
                                           ┌────────────────▼───────────────┐
                                           │ Data layer                      │
                                           │  models.py (SQLAlchemy ORM)     │
                                           │  database.py (engine, session)  │
                                           │  schemas.py (Pydantic I/O)      │
                                           └────────────────┬───────────────┘
                                                            │
                                                  ┌──────────▼──────────┐
                                                  │ SQLite               │
                                                  │ meeting_notes.db     │
                                                  └──────────────────────┘
```

## Request Lifecycle: Analyzing a Meeting

1. User pastes a transcript (or drags a file) on `/new-meeting`.
2. The page's JS calls `POST /api/meetings` (or `POST /api/meetings/upload`), which:
   - For uploads, calls `meeting_analyzer.extract_text_from_upload()` to convert
     TXT/MD/DOCX/PDF bytes into plain text.
   - Calls `meeting_analyzer.compute_statistics()` to get word count, speaker count,
     reading time, and rough topics - all done locally, no AI call needed.
   - Persists a new `Meeting` row with `status="pending"`.
3. The JS immediately calls `POST /api/meetings/{id}/analyze`, which:
   - Calls `ai_service.analyze_transcript()`, sending the transcript to the OpenAI Chat
     Completions API with `response_format={"type": "json_object"}` and a system prompt
     that defines the exact JSON schema expected back.
   - `ai_service._normalize_analysis()` defensively coerces the model's response into the
     expected shape (handles missing fields, wrong types, extra text) so a slightly
     malformed AI response never crashes the app.
   - `app._apply_analysis_to_meeting()` writes the structured fields onto the `Meeting` row
     and replaces its `ActionItem` rows, then commits.
4. The browser is redirected to `/meeting/{id}`, which server-renders the full analysis.

## Data Model

- **Meeting** - one row per transcript. Stores the raw text, computed statistics, and (once
  analyzed) the AI-generated analysis fields. List-valued analysis fields (discussion
  points, decisions, risks, etc.) are stored as JSON-encoded text columns for portability
  across database backends, and decoded via a Jinja2 filter (`from_json`) or
  `export_service.meeting_to_dict()` when read.
- **ActionItem** - one row per extracted action item, foreign-keyed to `Meeting`, with its
  own mutable `status` field so users can track progress independently of re-running
  analysis.
- **Report** - one row per generated "smart report" (short summary, executive report,
  meeting minutes, etc.), foreign-keyed to `Meeting`. Multiple reports of the same type can
  exist (e.g. regenerated versions); all are kept and shown newest-first.
- **UserPreference** - simple key/value store for lightweight app-level settings (default
  report format, reading speed assumption). Not intended for secrets - those live in
  environment variables only.

## Why These Design Choices

- **SQLite by default.** Zero external services to stand up for a portfolio demo or small
  team; the `DATABASE_URL` environment variable is honored by SQLAlchemy, so pointing at
  Postgres in production is a config change, not a code change.
- **JSON-encoded list columns instead of child tables.** Discussion points, decisions,
  risks, etc. are read-mostly and always rendered as a whole list; a JSON text column avoids
  six extra join tables for content that's never queried by individual list item, while
  action items (which DO need independent status updates and could be queried/filtered
  individually) get a real child table.
- **Provider-agnostic AI boundary.** `ai_service.py` exposes `analyze_transcript()`,
  `generate_report_variant()`, and `rewrite_summary()` as the only entry points the rest of
  the app calls. Swapping OpenAI for Anthropic Claude or Google Gemini means rewriting the
  inside of this one file, not touching routes, templates, or the database layer.
- **Server-rendered HTML + vanilla JS over an SPA.** For a document-analysis tool where each
  page is a distinct, mostly-static view (dashboard, history, one meeting's report), a full
  SPA framework adds build tooling and complexity without a matching UX benefit. Fetch-based
  JS handles the genuinely dynamic pieces (search-as-you-type, generating reports, exporting)
  without needing a virtual DOM.
- **Structured JSON prompting over free-text parsing.** Asking the model to return
  `response_format: json_object` against an explicit schema (rather than parsing markdown
  headers out of free text) makes analysis results reliable enough to store in typed
  database columns and render in structured UI (tables, badges, per-item status).

## Security Notes

- API keys are read exclusively from environment variables server-side; they are never
  embedded in HTML, JS, or API responses.
- Uploaded files are validated by extension and size (10 MB cap) before parsing; parser
  errors are caught and returned as 400s rather than raising unhandled exceptions.
- CORS origins are configurable via `ALLOWED_ORIGINS` rather than hard-coded to `*` in
  production deployments.
- SQLAlchemy's ORM query builder is used throughout (no raw string-interpolated SQL), which
  avoids SQL injection by construction.

See [PROJECT_REVIEW.md](PROJECT_REVIEW.md) for a candid assessment of current limitations
and recommended hardening for a larger-scale production deployment.
