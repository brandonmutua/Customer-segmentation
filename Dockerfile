# Build from the repository root:  docker build -t cvi-api:local .
# Python 3.14 matches the version the model artifacts and the pinned libraries were produced with.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# LightGBM needs the OpenMP runtime, which the slim base image does not include.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

RUN groupadd --system app \
 && useradd --system --gid app --create-home --shell /usr/sbin/nologin app

WORKDIR /app

# Dependencies first: this layer is cached until requirements.txt changes.
COPY requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt

# Same layout as the repository, so settings.py needs no changes
# (BASE_DIR=/app/backend, REPO_ROOT=/app, MODEL_DIR=/app/models, OUTPUT_DIR=/app/outputs).
COPY backend/ /app/backend/
COPY src/__init__.py src/customer_value_*.py /app/src/
COPY models/clv_card.json models/model_card.json models/production_*.joblib /app/models/
COPY outputs/clv_scores.csv outputs/clv_summary.md outputs/final_test_results.csv /app/outputs/

USER app
WORKDIR /app/backend
EXPOSE 8000

# Liveness only (see config/health.py). Needs 127.0.0.1 in DJANGO_ALLOWED_HOSTS.
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.environ.get('GUNICORN_BIND', '0.0.0.0:8000').rsplit(':', 1)[1]; urllib.request.urlopen('http://127.0.0.1:' + port + '/healthz', timeout=4)"

CMD ["gunicorn", "config.wsgi:application", "--config", "gunicorn.conf.py", "--no-control-socket"]
