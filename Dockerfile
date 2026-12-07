# syntax=docker/dockerfile:1
# check=error=true

ARG PYTHON_IMAGE=python:3.15.2-slim-trixie@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE} AS base
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_NO_DEFAULT_GROUPS=1
WORKDIR /app

FROM base AS deps
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    --mount=type=secret,id=uv_config,target=/etc/uv/uv.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --only-group inference --no-install-package qwen-audio-jev

FROM base AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 --no-log-init --no-create-home \
         --home-dir /tmp/home --shell /usr/sbin/nologin appuser

COPY --from=deps /opt/venv /opt/venv
COPY third_party/qwen-audio-jev third_party/qwen-audio-jev
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    --mount=type=secret,id=uv_config,target=/etc/uv/uv.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=README.md,target=README.md \
    --mount=type=bind,source=LICENSE,target=LICENSE \
    --mount=type=bind,source=src,target=src \
    UV_COMPILE_BYTECODE=0 uv sync --locked --only-group inference \
    && UV_COMPILE_BYTECODE=0 uv pip install --python /opt/venv/bin/python --no-deps \
      --reinstall-package qwen-audio-jev-playground . \
    && python -m compileall -q third_party/qwen-audio-jev/src \
      /opt/venv/lib/python*/site-packages/qwen_audio_jev_playground

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp/home \
    XDG_CACHE_HOME=/tmp/cache \
    TORCHINDUCTOR_CACHE_DIR=/tmp/cache/inductor \
    HF_HOME=/tmp/cache/huggingface \
    HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    DO_NOT_TRACK=1

ARG GIT_COMMIT=unknown
ARG SOURCE_DIGEST=unknown
ARG SOURCE_URL=""
ARG PYTHON_IMAGE
LABEL org.opencontainers.image.title="qwen-audio-jev-playground" \
      org.opencontainers.image.description="CPU playground for Qwen-Audio-3.1-Jev-Tiny (weights not included)" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.revision="${GIT_COMMIT}" \
      org.opencontainers.image.source="${SOURCE_URL}" \
      org.opencontainers.image.base.name="${PYTHON_IMAGE}" \
      qwen-audio-jev-playground.source-digest="${SOURCE_DIGEST}"

USER appuser
WORKDIR /work
ENTRYPOINT ["python", "-I", "-m", "qwen_audio_jev_playground.server"]
