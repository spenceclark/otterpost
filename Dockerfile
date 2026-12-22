FROM node:24-bookworm-slim AS web
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY artwork/ /app/artwork/
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS platform
WORKDIR /src
COPY platform/OtterPost.csproj ./
RUN dotnet restore
COPY platform/*.cs ./
RUN dotnet publish --no-restore -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS desk
WORKDIR /app
COPY --from=platform /out .
COPY --from=web /app/web/dist wwwroot
USER $APP_UID
ENTRYPOINT ["dotnet","OtterPost.dll"]

FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS runtime
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/otterpost/ backend/otterpost/
RUN uv sync --frozen --no-dev --no-editable
USER 65534:65534
CMD ["uvicorn", "otterpost.api.ingress:app", "--host", "0.0.0.0", "--port", "8000"]
