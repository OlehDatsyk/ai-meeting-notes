# AI Meeting Notes

> **Live demo:** [ai-meeting-notes-p0m7.onrender.com](https://ai-meeting-notes-p0m7.onrender.com) · **Repository:** [OlehDatsyk/ai-meeting-notes](https://github.com/OlehDatsyk/ai-meeting-notes)
>
> Hosted on Render's free plan, so the first visit after a quiet spell can take up to a minute while the service wakes up.

AI-powered meeting transcript analysis. Paste or upload a transcript and get an executive
summary, key decisions, action items with owners and deadlines, risks, open questions, and
purpose-built reports (meeting minutes, executive report, follow-up email, Slack update) -
generated in seconds and exportable as Markdown, PDF, TXT or JSON.

Built as a portfolio-quality reference implementation of a modern AI SaaS product: FastAPI
backend, server-rendered frontend (no build step), SQLite storage, and a clean provider
boundary so the AI engine can be swapped out.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Architecture](#architecture)
- [Installation](#installation)
- [Configuration](#configuration)
- [Environment Variables](#environment-variables)
- [Running Locally](#running-locally)
- [Deployment to Render](#deployment-to-render)
- [Deployment to Railway](#deployment-to-railway)
- [Project Structure](#project-structure)
- [REST API](#rest-api)
- [License](#license)
- [Future Improvements](#future-improvements)

---

## Overview

AI Meeting Notes turns a raw meeting transcript into structured meeting intelligence:

1. **Input** - paste text, or upload a `.txt`, `.md`, `.docx`, or `.pdf` file.
2. **Instant statistics** - word count, speaker count, estimated reading time, and rough
   topics are computed immediately, without calling the AI provider.
3. **AI analysis** - one call to the OpenAI API extracts an executive summary, meeting
   overview, key discussion points, decisions, action items (with assignee/priority/
   deadline), open questions, risks, recommendations, follow-up tasks, and suggestions for
   the next meeting.
4. **Smart reports** - generate a short summary, detailed summary, executive report, formal
   meeting minutes, follow-up email, Slack update, or a full markdown report, each tailored
   to that document type.
5. **Export** - download any meeting as Markdown, PDF, TXT, or JSON.

## Features

- Landing page, dashboard, new-meeting, meeting history, saved reports, settings, and about
  pages
- Paste transcript or drag-and-drop file upload (TXT / Markdown / DOCX / PDF)
- AI-generated executive summary, decisions, action items, risks, recommendations and more
- Editable action item status (Pending / In Progress / Done)
- Rewrite summary on demand ("make it shorter", "more formal tone", etc.)
- Seven smart report generators (short/detailed summary, executive report, meeting minutes,
  follow-up email, Slack update, markdown report)
- Search meeting history by title, keyword, topic, status, or date range
- Export to Markdown, PDF, TXT, JSON
- Light/dark mode with persisted preference
- Responsive, accessible UI with no JS framework or build step required

## Technology Stack

**Backend**
- Python 3.13
- FastAPI + Uvicorn
- SQLAlchemy 2.0 (SQLite by default; swappable via `DATABASE_URL`)
- Pydantic v2
- Jinja2 (server-rendered templates)
- OpenAI API (Chat Completions, JSON mode)
- python-docx, pypdf (file parsing)
- ReportLab (PDF export)

**Frontend**
- HTML5, CSS3 (custom design system, CSS variables, no framework)
- Vanilla JavaScript (fetch-based API client, no build step)
- Responsive layout, dark/light themes

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for a full breakdown of the request lifecycle, data
model, and module responsibilities. In short:

```
Browser (Jinja2-rendered HTML + vanilla JS)
        │  fetch() calls
        ▼
FastAPI app (app.py) ──▶ meeting_analyzer.py (file parsing, stats)
        │               ──▶ ai_service.py (OpenAI analysis, report generation)
        │               ──▶ export_service.py (Markdown/PDF/TXT/JSON export)
        ▼
SQLAlchemy ORM (models.py) ──▶ SQLite (meeting_notes.db)
```

## Installation

> New to Python or the command line? Use [INSTRUCTION.md](INSTRUCTION.md) instead - it's a
> complete beginner-friendly walkthrough.

```bash
git clone https://github.com/your-username/ai-meeting-notes.git
cd ai-meeting-notes
python3 -m venv venv
source venv/bin/activate # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env # then edit .env and add your OPENAI_API_KEY
uvicorn app:app --reload
```

Visit `http://127.0.0.1:3002`.

## Configuration

The app reads all configuration from environment variables (loaded from `.env` via
`python-dotenv` in local development). Nothing sensitive is hard-coded, and no API key is
ever sent to the browser.

## Environment Variables

| Variable          | Required | Default                        | Description                                             |
|--------------------|:--------:|---------------------------------|-----------------------------------------------------------|
| `OPENAI_API_KEY`   | Yes*     | -                               | Your OpenAI API key. *Required for AI analysis/reports; the app still runs without it (upload, stats, search, export all work). |
| `OPENAI_MODEL`     | No       | `gpt-4o-mini`                   | Chat Completions model used for analysis and reports.     |
| `DATABASE_URL`     | No       | `sqlite:///./meeting_notes.db`  | SQLAlchemy connection string. Swap for Postgres/MySQL if desired. |
| `PORT`             | No       | `3002`                          | Port the server listens on (Render/Railway set this automatically). |
| `ALLOWED_ORIGINS`  | No       | `*`                             | Comma-separated CORS origins, or `*` for any.              |
| `LOG_LEVEL`        | No       | `INFO`                          | Python logging level.                                      |

See `.env.example` for a ready-to-copy template.

## Running Locally

```bash
uvicorn app:app --reload
```

Or use the startup scripts, which create a virtual environment, install dependencies, check
your `.env`, and launch the app automatically:

- **Windows:** double-click `Start App.bat`
- **macOS:** double-click `Start App (Mac).command` (first run: `chmod +x "Start App (Mac).command"`)

Interactive API docs are available at `http://127.0.0.1:3002/docs` (Swagger UI) and
`http://127.0.0.1:3002/redoc` (ReDoc).

## Deployment to Render

1. Push this repository to GitHub.
2. In the [Render dashboard](https://dashboard.render.com), click **New > Blueprint** and
   select your repo. Render will detect `render.yaml` automatically.
3. When prompted, set the `OPENAI_API_KEY` secret (marked `sync: false` in the blueprint,
   so Render will ask for it rather than storing it in the repo).
4. Render builds with `pip install -r requirements.txt` and starts with
   `uvicorn app:app --host 0.0.0.0 --port $PORT`, matching `render.yaml`.
5. Once deployed, your app is live at `https://<your-service-name>.onrender.com`.

Manual setup (without the blueprint) works the same way: create a new **Web Service**,
point it at this repo, set the build/start commands above, and add `OPENAI_API_KEY` under
**Environment**.

## Deployment to Railway

1. Push this repository to GitHub.
2. In the [Railway dashboard](https://railway.app), click **New Project > Deploy from GitHub
   repo** and select this repo. Railway detects `railway.json` and uses Nixpacks to build.
3. Under **Variables**, add `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`,
   `ALLOWED_ORIGINS`, `LOG_LEVEL`).
4. Railway runs `pip install -r requirements.txt` to build and
   `uvicorn app:app --host 0.0.0.0 --port $PORT` to start, per `railway.json`.
5. Generate a public domain under **Settings > Networking** to get your live URL.

> **Persistent storage note:** both platforms' default filesystems are ephemeral on
> redeploy. The bundled SQLite database is great for demos and small teams; for production
> use with durable storage, either attach a persistent volume (Render disks, Railway
> volumes) or point `DATABASE_URL` at a managed Postgres instance - no code changes needed.

## Project Structure

```
ai-meeting-notes/
├── app.py # FastAPI app: routes, page rendering, REST API
├── database.py # SQLAlchemy engine/session setup
├── models.py # ORM models: Meeting, ActionItem, Report, UserPreference
├── schemas.py # Pydantic request/response models
├── meeting_analyzer.py # File parsing (TXT/MD/DOCX/PDF) + text statistics
├── ai_service.py # OpenAI integration: analysis + report generation
├── export_service.py # Markdown / PDF / TXT / JSON export
├── requirements.txt
├── README.md
├── LICENSE
├── .gitignore
├── .env.example
├── Dockerfile
├── render.yaml
├── railway.json
├── INSTRUCTION.md
├── PROJECT_REVIEW.md
├── API_DOCUMENTATION.md
├── ARCHITECTURE.md
├── Start App.bat
├── Start App (Mac).command
├── templates/ # Jinja2 HTML templates
├── static/
│   ├── css/style.css
│   └── js/app.js
└── uploads/ # Scratch space for uploaded files (not persisted long-term)
```

## REST API

Full reference in [API_DOCUMENTATION.md](API_DOCUMENTATION.md). Highlights:

| Method | Path                                      | Purpose                        |
|--------|--------------------------------------------|---------------------------------|
| POST   | `/api/meetings`                            | Create a meeting from pasted text |
| POST   | `/api/meetings/upload`                     | Upload a transcript file        |
| POST   | `/api/meetings/{id}/analyze`               | Run AI analysis                 |
| GET    | `/api/meetings`                            | List / search meetings          |
| GET    | `/api/meetings/{id}`                       | Get meeting detail              |
| DELETE | `/api/meetings/{id}`                       | Delete a meeting                |
| POST   | `/api/meetings/{id}/reports`               | Generate a report variant       |
| GET    | `/api/meetings/{id}/export/{format}`       | Export md/pdf/txt/json          |
| PATCH  | `/api/action-items/{id}`                   | Update action item status       |
| GET    | `/api/settings` / POST `/api/settings`     | Read/write preferences          |
| GET    | `/api/health`                              | Health check                    |

## License

MIT - see [LICENSE](LICENSE).

## Future Improvements

See the "Future Features" section of [PROJECT_REVIEW.md](PROJECT_REVIEW.md) for a longer
list. Highlights: user accounts/multi-tenancy, real-time transcription ingestion, calendar
integration, streaming AI responses, additional model providers (Anthropic Claude, Google
Gemini), and role-based sharing of meeting reports across a team.
