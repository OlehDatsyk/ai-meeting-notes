# PROJECT_REVIEW.md

An honest self-review of the current codebase: what's solid, what's cut for scope, and what
I'd change before running this for a real team beyond a demo/portfolio context. Nothing here
has been silently fixed in the code - this is a report, not a changelog.

---

## Architecture Review

**Strengths**
- Clean separation of concerns: routing (`app.py`), file/text processing
  (`meeting_analyzer.py`), AI integration (`ai_service.py`), export (`export_service.py`),
  and persistence (`database.py` / `models.py`) each live in their own module with a narrow
  interface.
- The AI provider boundary (`analyze_transcript`, `generate_report_variant`,
  `rewrite_summary`) is the only place that knows about OpenAI specifically. Swapping in
  Claude or Gemini touches one file.
- List-valued analysis fields are stored as JSON text columns rather than exploded into six
  join tables, which matches how they're actually used (always read/written as a whole
  list) - action items get a real child table because they need independent per-row status
  updates.
- No SPA framework/build step; server-rendered Jinja2 + a small `fetch()`-based JS layer
  keeps the whole app deployable as a single Python process.

**Weaknesses / scope cuts**
- **Single-tenant, no auth.** There's no concept of a user account - anyone who can reach
  the deployed URL can view, delete, or export every meeting in the database. Fine for a
  personal tool or portfolio demo; not fine for a real multi-person team without adding
  authentication and per-user/workspace scoping.
- **SQLite as the default store.** Great for zero-config local dev and small deployments,
  but SQLite doesn't handle concurrent writes from multiple app instances well, and
  Render/Railway's default filesystems are ephemeral on redeploy. `DATABASE_URL` already
  supports swapping to Postgres with no code changes - that swap plus a persistent disk (or
  managed Postgres) is the right move before real production use.
- **No schema migration tool.** `init_db()` calls `Base.metadata.create_all()`, which
  creates missing tables but never alters existing ones. Any future column change needs a
  manual migration (or Alembic) rather than being handled automatically.

---

## Code Quality

**Strengths**
- Type-annotated Pydantic schemas validate every request/response boundary.
- `ai_service._normalize_analysis()` defensively coerces whatever the model returns (wrong
  types, missing keys, non-list values) into the expected shape, so a slightly malformed AI
  response can't crash the request - this was verified with a deliberately malformed input
  during testing.
- Consistent error handling: file parsing, AI calls, and export generation are all wrapped
  in try/except blocks that translate internal exceptions into appropriate HTTP status
  codes (400/404/413/502/503) with human-readable `detail` messages.
- The full request path was manually smoke-tested end-to-end during development: server
  boot, all page routes, meeting creation (paste + upload for TXT/DOCX/PDF), search,
  analyze-without-key error path, action item status update, all four export formats
  (including opening the generated PDF and confirming extractable text), and settings
  read/write.

**Weaknesses**
- **No automated test suite.** Testing was done manually via curl during development; there
  are no `pytest` unit/integration tests checked into the repo, so regressions wouldn't be
  caught automatically in CI. Adding `tests/` with FastAPI's `TestClient` covering the
  routes above would be the highest-value next addition.
- **Duplicate stats logic risk.** `word_count`/`speaker_count` are computed once at
  creation time (`meeting_analyzer.compute_statistics`) and stored; if the transcript were
  ever editable after creation, these would go stale. Currently transcripts are immutable
  after creation, so this isn't an active bug, but it's a constraint worth documenting (and
  is documented here).
- **Speaker detection is a heuristic**, not NLP-based diarization. It matches lines of the
  form `Name: text` at the start of a line, which works well for typical
  transcript/meeting-notes formats but will under- or over-count speakers on transcripts
  that don't follow that convention (e.g. auto-generated transcripts with timestamps
  embedded in the speaker line).

---

## Security Review

**In place**
- API keys read only from environment variables, never exposed to the browser or returned
  in any API response.
- SQLAlchemy's query builder is used exclusively (no raw/string-interpolated SQL), which
  prevents SQL injection by construction.
- File uploads are validated by extension and capped at 10 MB before parsing; parser
  failures are caught and returned as 400s instead of raising unhandled server errors.
- CORS origins are configurable via `ALLOWED_ORIGINS` rather than hard-coded permissively.

**Recommended before broader/production use**
- **Add authentication.** There is currently no login system; every API route is open to
  anyone who can reach the server. At minimum, an API key or session-based auth gate should
  sit in front of the `/api/*` routes for any non-local deployment.
- **Rate-limit AI-calling endpoints.** `/analyze`, `/reports`, and `/rewrite-summary` each
  trigger a billed OpenAI API call with no rate limiting, so a malicious or buggy client
  could run up a large bill. Adding per-IP or per-user request throttling (e.g. via
  `slowapi`) is a natural next step.
- **No malware/macro scanning on uploaded DOCX files.** `python-docx` only reads text and
  ignores macros, so this isn't directly exploitable through this app's own processing, but
  if uploaded files were ever persisted and later opened elsewhere, standard file-scanning
  hygiene would apply. Currently uploaded files are parsed in-memory and never written to
  disk, which limits this risk.
- **No CSRF tokens on state-changing requests.** Because the API is stateless (no cookie
  based session auth) this isn't currently exploitable, but if cookie-based auth is added
  later, CSRF protection should be added alongside it.

---

## Performance

- File parsing and statistics computation are synchronous and CPU-light; they complete in
  well under 100ms for typical (few-thousand-word) transcripts.
- AI analysis and report generation are the dominant latency source (typically several
  seconds, bounded by the OpenAI API itself) and are surfaced to the user with a loading
  spinner rather than blocking silently.
- **No streaming.** Responses from the AI are awaited in full before being returned to the
  browser. For very long transcripts or the more verbose report types (executive report,
  meeting minutes), streaming the model's output token-by-token to the UI would make long
  waits feel more responsive - a good candidate for a future iteration using FastAPI's
  `StreamingResponse` plus the OpenAI streaming API.
- **No caching.** Re-generating the same report type twice makes two full AI calls; a
  content-hash-based cache could avoid redundant spend on unchanged transcripts.

---

## Scalability Suggestions

- Move from SQLite to a managed Postgres instance (`DATABASE_URL` already supports this)
  once running with more than one app instance or expecting meaningful concurrent write
  load.
- Move uploaded-file handling and any future persisted exports to object storage (S3-
  compatible) rather than local disk, so the app can run as multiple stateless instances
  behind a load balancer.
- Introduce a background task queue (e.g. Celery, RQ, or FastAPI `BackgroundTasks` backed by
  a proper broker) for AI analysis and report generation, so large batches of meetings could
  be processed asynchronously instead of holding an HTTP request open for the duration of
  the AI call.
- Add response pagination controls to the History UI (the API already supports
  `limit`/`offset`; the frontend currently just requests up to 50 results and doesn't yet
  expose "load more" / page controls).

---

## Future Features

- User accounts and per-workspace/team scoping of meetings.
- Calendar integration (Google Calendar / Outlook) to auto-import meeting metadata and
  attendee lists.
- Live/streaming transcription ingestion (e.g. from a meeting bot) rather than only
  post-hoc paste/upload.
- Slack/Teams app integration to post the "Slack Update" report directly to a channel
  instead of copy-pasting.
- Additional AI provider support (Anthropic Claude, Google Gemini) selectable per-workspace,
  built on the existing provider-agnostic service boundary.
- Role-based sharing: read-only report links, per-meeting collaborators.
- Automated test suite (pytest + FastAPI TestClient) and a CI pipeline running it on every
  push.
