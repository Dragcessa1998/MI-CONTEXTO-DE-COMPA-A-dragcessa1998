FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/nexova-venv \
    PYTHONPATH=/workspace:/workspace/services/api

RUN pip install --no-cache-dir uv==0.8.13

RUN groupadd --system --gid 10001 nexova \
    && useradd --system --uid 10001 --gid nexova --home-dir /nonexistent --shell /usr/sbin/nologin nexova

WORKDIR /workspace

# Copy every local package referenced by the API lockfile before installing it.
COPY --chown=nexova:nexova data ./data
COPY packages/shared ./packages/shared
COPY --chown=nexova:nexova services /workspace/services
COPY --chown=nexova:nexova docs/company-knowledge-base /workspace/docs/company-knowledge-base
WORKDIR /workspace/services/api
RUN uv sync --frozen --no-dev \
    && install -d -o nexova -g nexova /var/lib/nexova

ENV PATH="/opt/nexova-venv/bin:${PATH}"

EXPOSE 8000

USER nexova

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
