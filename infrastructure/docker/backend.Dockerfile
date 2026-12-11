# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10

# Optional mirror for slow or unstable networks: docker compose build --build-arg PIP_INDEX_URL=<mirror>/simple
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL}

RUN useradd --create-home --uid 1000 app

WORKDIR /app

FROM base AS dev
COPY requirements/ requirements/
# Optional build secret "extra_ca": CA bundle for builds behind a TLS-intercepting proxy.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -f /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r requirements/dev.txt
COPY . .
USER app
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# OCR worker: same code, plus PaddlePaddle + PaddleOCR (CPU). Consumes only the "ocr" queue.
# OCR models are downloaded on first use into the volume mounted at /home/app/.paddlex
# (source: PADDLE_PDX_MODEL_SOURCE = huggingface | bos | modelscope | aistudio).
FROM base AS ocr
# libgomp1: OpenMP runtime required by PaddlePaddle CPU.
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements/ requirements/
# PaddleX pulls the GUI build of OpenCV (needs libGL); swap it for the headless build of the same version.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -f /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r requirements/ml.txt \
    && v=$(pip show opencv-contrib-python | sed -n 's/^Version: //p') \
    && pip uninstall -y opencv-contrib-python && pip install "opencv-contrib-python-headless==$v"
COPY . .
RUN mkdir -p /home/app/.paddlex && chown app:app /home/app/.paddlex
USER app
CMD ["celery", "-A", "config", "worker", "-l", "info", "-Q", "ocr", "--concurrency", "1"]

FROM base AS prod
COPY requirements/ requirements/
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -f /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r requirements/prod.txt
COPY . .
RUN DJANGO_SECRET_KEY=build-only DATABASE_URL=sqlite:////tmp/build.db \
    DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py collectstatic --noinput
USER app
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
