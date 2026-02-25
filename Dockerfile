# Multi-stage Dockerfile optimized for significantly smaller Streamlit runtime images.
# Techniques used:
# - Multi-stage build (builder + runtime)
# - Runtime-only curated deps (omit heavy optional extras like pyarrow/pydeck/pillow/altair)
# - pip --no-cache-dir and no pip version checks
# - prune caches/tests and remove pip/setuptools from final venv
# - minimal runtime image (distroless Python)

FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY requirements.runtime.txt ./requirements.runtime.txt

RUN python -m venv --copies /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip setuptools wheel \
    && /opt/venv/bin/pip install --no-cache-dir --no-deps streamlit \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.runtime.txt \
    && find /opt/venv -type d -name "__pycache__" -prune -exec rm -rf {} + \
    && find /opt/venv -type f -name "*.pyc" -delete \
    && find /opt/venv/lib/python3.11/site-packages -type d \( -name tests -o -name test \) -prune -exec rm -rf {} + \
    && rm -rf /opt/venv/lib/python3.11/site-packages/pip* \
    && rm -rf /opt/venv/lib/python3.11/site-packages/setuptools* \
    && rm -rf /opt/venv/lib/python3.11/site-packages/wheel* \
    && rm -f /opt/venv/bin/pip /opt/venv/bin/pip3 /opt/venv/bin/pip3.11

FROM gcr.io/distroless/python3-debian12 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src:/opt/venv/lib/python3.11/site-packages \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY src ./src

EXPOSE 8501

ENTRYPOINT []
CMD ["/usr/bin/python3", "-m", "streamlit", "run", "app/main.py", "--server.port=8501", "--server.address=0.0.0.0"]
