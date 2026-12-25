# Build the React learning platform.
FROM node:22-bookworm-slim AS frontend-build
WORKDIR /workspace
COPY package.json ./
RUN npm install --no-audit --no-fund
COPY index.html vite.config.ts tsconfig.json ./
COPY frontend ./frontend
RUN npm run build

# Runtime includes Node only for the isolated PGlite SQL runner and Python/FastAPI for the API.
# No database credentials are passed into the frontend build stage.
FROM node:22-bookworm-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    PORT=10000
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY backend/package.json /app/backend/package.json
RUN cd /app/backend && npm install --omit=dev --no-audit --no-fund
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
COPY backend/app /app/backend/app
COPY packages /app/packages
COPY course-packages /app/course-packages
COPY scripts /app/scripts
# Course ZIPs are generated from canonical source folders at image build time.
RUN PYTHONPATH=/app/backend python /app/scripts/rebuild_course_packages.py
COPY --from=frontend-build /workspace/dist /app/backend/static
RUN groupadd --system careeros && useradd --system --gid careeros --home-dir /app careeros \
    && chown -R careeros:careeros /app
USER careeros
EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
