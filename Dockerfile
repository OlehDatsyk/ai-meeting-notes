# =============================================================================
# AI Meeting Notes - Dockerfile
# Multi-purpose image suitable for Render, Railway, Fly.io, or any container
# platform. Builds a slim Python 3.13 image and runs the app with uvicorn.
# =============================================================================

FROM python:3.13-slim

# Prevent Python from writing .pyc files and buffering stdout/stderr.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies needed by python-docx / pypdf / reportlab.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source.
COPY . .

# Ensure runtime directories exist.
RUN mkdir -p uploads exports

# Render/Railway provide $PORT at runtime; default to 3002 for local `docker run`.
ENV PORT=3002
EXPOSE 3002

# Basic healthcheck hitting the health endpoint.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT','3002') + '/api/health')" || exit 1

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT}"]
