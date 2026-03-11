FROM nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04

ARG SERVICE_COMMIT=9c4f7a02095afbfac20d75a8e15fd74aa43553bb
ARG SOURCE_REPO=https://github.com/<your-user>/<your-repo>
ARG HF_TOKEN=

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MODEL_ROOT=/opt/models \
    RESULTS_DIR=/data/jobs \
    CACHE_DIR=/data/cache \
    LOW_VRAM=auto \
    ZIMAGE_KEEP_ON_GPU=auto \
    HIGH_VRAM_THRESHOLD_GB=40 \
    HOST=0.0.0.0 \
    PORT=8000 \
    SERVICE_COMMIT=${SERVICE_COMMIT}

LABEL org.opencontainers.image.source="${SOURCE_REPO}" \
      org.opencontainers.image.revision="${SERVICE_COMMIT}"

RUN apt-get update && apt-get install -y \
    python3.10 \
    python3-pip \
    python3.10-dev \
    build-essential \
    git \
    git-lfs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/app

COPY pre-requirements.txt requirements.lock requirements.txt ./
RUN python3 -m pip install -r pre-requirements.txt && \
    python3 -m pip install -r requirements.lock

COPY . .

RUN mkdir -p "${RESULTS_DIR}" "${CACHE_DIR}"

RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model z_image_turbo --group 0
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model z_image_turbo --group 1
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model z_image_turbo --group 2
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model z_image_turbo --group 3
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model z_image_turbo --group 4
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model z_image_turbo --group 5

RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis2 --group 0
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis2 --group 1
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis2 --group 2
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis2 --group 3
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis2 --group 4
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis2 --group 5

RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis_image_large --group 0
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis_image_large --group 1
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model trellis_image_large --group 2

RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model dinov3 --group 0
RUN HF_TOKEN="${HF_TOKEN}" HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}" \
    python3 -m backend.download_models --model birefnet --group 0

EXPOSE 8000

CMD ["python3", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
