"""
meeting_analyzer.py
--------------------
Utilities for turning uploaded files (TXT, Markdown, DOCX, PDF) into plain
text, and for computing lightweight statistics about a meeting transcript
(word count, speaker count, estimated reading time, rough topic extraction)
without requiring an AI API call. These heuristics are used to power the
"Meeting Statistics" cards instantly, before/independently of the AI
analysis step.
"""

import io
import re
from collections import Counter
from typing import Dict, List, Optional

# Third-party parsers (declared in requirements.txt)
import docx  # python-docx
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".txt", ".md", ".markdown", ".docx", ".pdf"}
MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

# A conservative English stopword list used only for rough topic extraction.
_STOPWORDS = {
    "the", "and", "a", "to", "of", "in", "is", "it", "that", "for", "on",
    "we", "you", "i", "this", "was", "with", "as", "are", "be", "have",
    "has", "will", "so", "at", "but", "or", "not", "if", "our", "your",
    "they", "he", "she", "them", "his", "her", "an", "by", "just", "can",
    "do", "did", "does", "then", "than", "there", "here", "about", "into",
    "up", "out", "what", "when", "who", "how", "which", "would", "could",
    "should", "also", "some", "all", "any", "one", "two", "get", "got",
    "going", "think", "know", "yeah", "okay", "ok", "like", "really", "um",
    "uh", "well", "actually", "right", "us", "let's", "im", "its", "im",
    "from", "were", "been", "am", "these", "those", "such",
}

SPEAKER_LINE_RE = re.compile(r"^\s*([A-Z][A-Za-z0-9 .'\-]{0,40}):\s+")


class UnsupportedFileTypeError(Exception):
    pass


class FileTooLargeError(Exception):
    pass


def extract_text_from_upload(filename: str, content: bytes) -> str:
    """Dispatch to the correct parser based on file extension."""
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise FileTooLargeError(
            f"File exceeds maximum allowed size of {MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB."
        )

    lower = filename.lower()
    if lower.endswith(".txt"):
        return content.decode("utf-8", errors="ignore")
    if lower.endswith(".md") or lower.endswith(".markdown"):
        return content.decode("utf-8", errors="ignore")
    if lower.endswith(".docx"):
        return _extract_docx(content)
    if lower.endswith(".pdf"):
        return _extract_pdf(content)

    raise UnsupportedFileTypeError(
        f"Unsupported file type for '{filename}'. Allowed types: "
        f"{', '.join(sorted(ALLOWED_EXTENSIONS))}"
    )


def _extract_docx(content: bytes) -> str:
    document = docx.Document(io.BytesIO(content))
    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
    # Also pull text out of any tables in the document.
    for table in document.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                paragraphs.append(row_text)
    return "\n".join(paragraphs)


def _extract_pdf(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    pages_text = []
    for page in reader.pages:
        text = page.extract_text() or ""
        pages_text.append(text)
    return "\n".join(pages_text)


def compute_statistics(transcript: str) -> Dict:
    """Compute word count, speaker count, reading time and rough topics."""
    words = re.findall(r"\b[\w'-]+\b", transcript)
    word_count = len(words)

    speakers = set()
    for line in transcript.splitlines():
        match = SPEAKER_LINE_RE.match(line)
        if match:
            speakers.add(match.group(1).strip())
    speaker_count = len(speakers) if speakers else 0

    # Average adult reading speed ~200-230 wpm; use 200 for a conservative estimate.
    reading_time_minutes = max(1, round(word_count / 200))

    topics = _extract_topics(words)

    return {
        "word_count": word_count,
        "speaker_count": speaker_count,
        "reading_time_minutes": reading_time_minutes,
        "topics": topics,
        "detected_speakers": sorted(speakers),
    }


def _extract_topics(words: List[str], top_n: int = 8) -> List[str]:
    normalized = [w.lower() for w in words if len(w) > 3 and w.lower() not in _STOPWORDS]
    counts = Counter(normalized)
    most_common = [word for word, _ in counts.most_common(top_n)]
    return [w.capitalize() for w in most_common]


def estimate_duration_minutes(transcript: str) -> Optional[int]:
    """Try to infer a meeting duration from explicit timestamps in the
    transcript (e.g. '00:00:00' ... '01:12:30'). Returns None if no
    timestamps are found."""
    timestamps = re.findall(r"\b(\d{1,2}):(\d{2}):(\d{2})\b", transcript)
    if len(timestamps) < 2:
        timestamps2 = re.findall(r"\b(\d{1,2}):(\d{2})\b", transcript)
        if len(timestamps2) < 2:
            return None
        first = int(timestamps2[0][0]) * 60 + int(timestamps2[0][1])
        last = int(timestamps2[-1][0]) * 60 + int(timestamps2[-1][1])
        duration = abs(last - first)
        return duration if duration > 0 else None

    def to_seconds(t):
        h, m, s = t
        return int(h) * 3600 + int(m) * 60 + int(s)

    first = to_seconds(timestamps[0])
    last = to_seconds(timestamps[-1])
    duration_seconds = abs(last - first)
    if duration_seconds <= 0:
        return None
    return round(duration_seconds / 60)
