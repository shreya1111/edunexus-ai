FROM node:22-bookworm-slim AS ui
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build
FROM python:3.13-slim
WORKDIR /app/api
RUN pip install --no-cache-dir uv==0.12.5 && mkdir /jobs /private && chown 10001 /private /jobs
COPY api/pyproject.toml api/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY api/ ./
COPY fixtures/Sampling.docx fixtures/Routing.pdf fixtures/NormalForms.doc /app/fixtures/
COPY --from=ui /web/dist /app/web/dist
ENV PATH="/app/api/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 HOME=/tmp EDUNEXUS_CONTAINER=1 UPLOAD_DIR=/private
USER 10001
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
