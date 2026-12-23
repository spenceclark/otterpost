FROM node:24-bookworm-slim AS web
WORKDIR /app/web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY artwork/ /app/artwork/
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS runtime
WORKDIR /app
ENV OTEL_INSTRUMENTATION_A2A_SDK_ENABLED=false UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/otterpost/ backend/otterpost/
RUN uv sync --frozen --no-dev --no-editable
USER 65534:65534
CMD ["uvicorn", "otterpost.api.ingress:app", "--host", "0.0.0.0", "--port", "8000"]

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS hosted-build
WORKDIR /src
COPY platform/OtterPost.csproj ./
RUN dotnet restore
COPY platform/*.cs deploy/vendor.patch ./
RUN sed -i 's/\r$//' *.cs vendor.patch && git apply --check vendor.patch && git apply vendor.patch
RUN dotnet publish --no-restore -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS hosted-vendor
WORKDIR /app
COPY --from=hosted-build /out .
USER $APP_UID
ENTRYPOINT ["dotnet","Logistics.dll"]

FROM runtime AS migrations
USER root
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client && rm -rf /var/lib/apt/lists/*
COPY db/ /db/
COPY deploy/migrate.py deploy/bootstrap.sql /deploy/
USER 65534:65534
CMD ["python", "/deploy/migrate.py"]

FROM runtime AS portal
COPY --from=web /app/web/dist /app/wwwroot
CMD ["uvicorn", "otterpost.api.bff:app", "--host", "0.0.0.0", "--port", "8000"]
