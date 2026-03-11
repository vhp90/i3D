# Image Build and GHCR Push Guide

This document is for the team responsible for building and publishing the backend Docker image for the TRELLIS.2 demo backend.

It explains:
- what this image contains
- what must be prepared before building
- how to build it in a fresh Lightning Studio
- how to push it to GitHub Container Registry (GHCR)
- how to hand the final image to the deployment team

## What This Image Contains

The image builds the backend-only service for this project:

- FastAPI backend
- Z-Image-Turbo BF16 variant
- TRELLIS.2
- pinned Python dependencies
- pinned model snapshots downloaded during `docker build`

The container starts the API automatically on port `8000`.

Relevant files:
- [Dockerfile](D:/project/I3D/Dockerfile)
- [backend/download_models.py](D:/project/I3D/backend/download_models.py)
- [backend/version.py](D:/project/I3D/backend/version.py)

## Important Build Facts

1. Docker is already available in Lightning Studio.
2. Images built inside a Studio are not permanent unless pushed to a registry.
3. This build downloads model snapshots during the Docker build itself.
4. A Hugging Face token is required at build time.
5. The final image is large, so give the Studio enough disk.
6. This project intentionally uses a BF16 Z-Image-Turbo snapshot so the image does not carry unnecessary FP32 weights that are immediately cast down at runtime.

## Before Starting

Make sure these are ready before opening the Studio:

### 1. Push the latest code to GitHub

The Studio should build from the latest pushed backend code, not from an old branch or stale commit.

### 2. Have a Hugging Face token

You need a Hugging Face token with access to the models used by this project, including any gated model access already accepted on that Hugging Face account.

This token is passed into the Docker build as:

```bash
--build-arg HF_TOKEN=...
```

### 3. Have a GitHub classic personal access token

For the easiest workflow, create one classic GitHub PAT with:

- `write:packages`
- `read:packages`

This is used to log in to GHCR and push the image.

## GHCR Basics

You do not need to manually create a separate GHCR repository first.

The container package is usually created automatically the first time you push an image.

Example image name:

```bash
ghcr.io/your-github-username/trellis2-backend:latest
```

Meaning:
- `ghcr.io` = GitHub Container Registry
- `your-github-username` = your GitHub account or org
- `trellis2-backend` = image/package name
- `latest` = tag

## Recommended Tagging Strategy

For simplicity, push two tags:

- `latest`
- a stable version tag such as `v1`

Example:

```bash
ghcr.io/your-github-username/trellis2-backend:latest
ghcr.io/your-github-username/trellis2-backend:v1
```

Why this is useful:
- `latest` is easy for quick testing
- `v1` gives the deployment team a stable known-good tag

## Recommended Lightning Studio Setup

Use a fresh Lightning Studio with:

- machine: `1 x L4` if you want to smoke-test the API after building
- enough disk space: recommended at least `150 GB`

The GPU is mainly needed for a runtime smoke test. The Docker image itself can still be built without using GPU inference during the build.

## Step-by-Step Build in a Fresh Lightning Studio

### 1. Clone the repo

```bash
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>
```

If you need a specific branch:

```bash
git checkout <branch-name>
```

### 2. Set environment variables

Replace the placeholder values before running:

```bash
export HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxx
export GHCR_USER=<your-github-username>
export GHCR_PAT=<your-github-classic-pat>
export REPO_URL=https://github.com/<your-user>/<your-repo>
export IMAGE_NAME=ghcr.io/$GHCR_USER/trellis2-backend
```

### 3. Log in to GHCR

```bash
echo "$GHCR_PAT" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
```

### 4. Build the image

Build with both tags:

```bash
docker build \
  --build-arg SERVICE_COMMIT=$(git rev-parse HEAD) \
  --build-arg SOURCE_REPO=$REPO_URL \
  --build-arg HF_TOKEN=$HF_TOKEN \
  -t $IMAGE_NAME:latest \
  -t $IMAGE_NAME:v1 \
  .
```

This does all of the following:
- installs pinned dependencies
- copies the backend code
- downloads pinned model snapshots into the image in multiple smaller Docker layers
- prepares the image to start Uvicorn on port `8000`

### 5. Optional smoke test before push

If the Studio has a GPU, run:

```bash
docker run -d --rm --name trellis-test --gpus all -p 8000:8000 $IMAGE_NAME:latest
```

Then check:

```bash
curl http://127.0.0.1:8000/health
docker logs trellis-test --tail 100
```

Notes:
- the first health check may return not-ready while models are loading
- wait a little and retry if needed

To stop the test container:

```bash
docker stop trellis-test
```

### 6. Push the image to GHCR

```bash
docker push $IMAGE_NAME:latest
docker push $IMAGE_NAME:v1
```

### 7. Capture the final image reference

The deployment team should receive at least:

- image name
- stable tag
- optional digest

To view the pushed digest:

```bash
docker inspect --format='{{index .RepoDigests 0}}' $IMAGE_NAME:v1
```

Share the result with the deployment team.

## What the Deployment Team Needs

Give them:

- image: `ghcr.io/<your-github-username>/trellis2-backend:v1`
- port: `8000`
- if the GHCR image is private:
  - username: your GitHub username
  - password: GitHub classic PAT with `read:packages`

Recommended deployment environment variables:

```env
CORS_ALLOW_ORIGINS=http://localhost:3000,https://your-frontend-domain
LOW_VRAM=auto
ZIMAGE_KEEP_ON_GPU=auto
HIGH_VRAM_THRESHOLD_GB=40
MAX_QUEUE_SIZE=4
CLEAN_RESULTS_ON_STARTUP=true
```

## Runtime VRAM Behavior

The backend already supports automatic VRAM policy selection.

Default behavior:
- GPUs with less than `40 GB` VRAM:
  - `LOW_VRAM=true`
  - `ZIMAGE_KEEP_ON_GPU=false`
- GPUs with `40 GB` or more:
  - `LOW_VRAM=false`
  - `ZIMAGE_KEEP_ON_GPU=true`

These can still be overridden later at deployment time without rebuilding the image.

Examples:

```env
LOW_VRAM=true
ZIMAGE_KEEP_ON_GPU=false
```

or

```env
LOW_VRAM=false
ZIMAGE_KEEP_ON_GPU=true
```

## Common Failure Cases

### Hugging Face download fails

Symptoms:
- `401`
- `403`
- model snapshot download errors during `docker build`

Cause:
- missing `HF_TOKEN`
- wrong token
- token account has not accepted access for a gated model

### GHCR login or push fails

Symptoms:
- `unauthorized`
- push denied

Cause:
- wrong GitHub username
- wrong PAT
- PAT is not a classic token
- PAT is missing `write:packages`

### Lightning Studio runs out of disk

Symptoms:
- `no space left on device`

Cause:
- Studio disk too small for CUDA base image + dependencies + model snapshots

### Push/upload retries are slow

The Dockerfile now downloads the model snapshots in smaller layers instead of one giant combined layer.

This does not make the final image tiny, but it does help with:
- smaller individual upload chunks
- better retry behavior on failed pushes
- reusing already-uploaded layers across rebuilds

### Health check does not become ready immediately

Cause:
- models are still loading on first container start

Action:
- wait and retry `/health`

## Copy-Paste Build Commands

Use this block after replacing the placeholders:

```bash
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>

export HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxx
export GHCR_USER=<your-github-username>
export GHCR_PAT=<your-github-classic-pat>
export REPO_URL=https://github.com/<your-user>/<your-repo>
export IMAGE_NAME=ghcr.io/$GHCR_USER/trellis2-backend

echo "$GHCR_PAT" | docker login ghcr.io -u "$GHCR_USER" --password-stdin

docker build \
  --build-arg SERVICE_COMMIT=$(git rev-parse HEAD) \
  --build-arg SOURCE_REPO=$REPO_URL \
  --build-arg HF_TOKEN=$HF_TOKEN \
  -t $IMAGE_NAME:latest \
  -t $IMAGE_NAME:v1 \
  .

docker push $IMAGE_NAME:latest
docker push $IMAGE_NAME:v1
```

## References

- [README.md](D:/project/I3D/README.md)
- [Dockerfile](D:/project/I3D/Dockerfile)
- [FRONTEND_INTEGRATION.md](D:/project/I3D/FRONTEND_INTEGRATION.md)
