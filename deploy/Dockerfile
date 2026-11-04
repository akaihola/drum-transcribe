FROM docker.io/python:3.12-slim
WORKDIR /app
# ffmpeg: ingest._as_source (links' downloads, videos)
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY src ./src
# no-deps keeps the ML stack out; numpy is the one web-app import,
# boto3 reaches the buckets (Vast: plain HTTP)
RUN pip install --no-deps --no-cache-dir . && pip install --no-cache-dir numpy boto3
COPY deploy/sync_bucket.py ./
COPY deploy/container-start.sh ./deploy/
ENV PORT=8080
# YouTube links: their sound comes through Dallapé, which YouTube serves
ENV DALLAPE_URL=https://dallape.vempai.men
# Phones list their own songs first, then everyone's; "mine": only their own
ENV PHONE_SONGS=mine-first
CMD ["sh", "deploy/container-start.sh"]
