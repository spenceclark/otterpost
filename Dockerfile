FROM node:24-bookworm-slim AS web
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY artwork/ /app/artwork/
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS runtime
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/otterpost/ backend/otterpost/
RUN uv sync --frozen --no-dev --no-editable
COPY --from=web /app/web/dist web/dist
USER 65534:65534
CMD ["uvicorn", "otterpost.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
