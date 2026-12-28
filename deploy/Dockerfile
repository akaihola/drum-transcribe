# The web app: just its own code, ffmpeg and two libraries, at the versions
# and checksums in uv.lock. Build steps: docs/operations.md.
FROM docker.io/python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.5@sha256:32a7bb39b496babbd997b0a39a4d66c126bdaf5661b302bf6f06abda8deca6ff /uv /usr/local/bin/
WORKDIR /app
# ffmpeg: ingest._as_source (links' downloads, videos)
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock ./
# numpy is the one web-app import, boto3 reaches the buckets (Vast: plain
# HTTP); the ML stack stays out
RUN uv sync --locked --only-group web --no-install-project --no-cache --no-python-downloads
COPY src ./src
COPY docs/style-guide.html ./docs/
COPY deploy/sync_bucket.py ./
COPY deploy/container-start.sh ./deploy/
# Not root: the app writes only its key file and output/, both in here
RUN useradd app && install -d -o app output && chown app .
USER app
ENV PATH=/app/.venv/bin:$PATH PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
ENV PORT=8080
# Phones list their own songs first, then everyone's; "mine": only their own
ENV PHONE_SONGS=mine-first
CMD ["sh", "deploy/container-start.sh"]
