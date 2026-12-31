# syntax=docker/dockerfile:1

FROM python:3.13-slim-trixie AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first: they change less often than the code, so this layer is reused.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md LICENSE ./
COPY redalia ./redalia
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13-slim-trixie
LABEL org.opencontainers.image.title="ReDalia" \
      org.opencontainers.image.description="Italian movies and series on Stremio, through your own TorBox, Real-Debrid or AllDebrid account" \
      org.opencontainers.image.source="https://github.com/muntalgk/redalia" \
      org.opencontainers.image.licenses="AGPL-3.0-only"
RUN useradd --uid 1000 --create-home redalia && install -d -o redalia -g redalia /app/data
COPY --from=builder /app/.venv /app/.venv
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 DATA_DIR=/app/data
USER redalia
VOLUME /app/data
EXPOSE 7166
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s \
  CMD python -c "import os, urllib.request as r; r.urlopen('http://127.0.0.1:' + (os.environ.get('PORT') or '7166') + '/health', timeout=4)"
CMD ["redalia"]
