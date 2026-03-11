# TRELLIS.2 Backend Demo Engine

This repository now runs as a FastAPI backend for `Z-Image-Turbo (BF16) -> TRELLIS.2 -> GLB` generation.

## API
- `GET /health`
- `POST /generate/image-to-3d`
- `POST /generate/text-to-image-to-3d`
- `GET /result/{job_id}`
- `GET /result/{job_id}/glb`
- `GET /result/{job_id}/preview-image`

`POST /generate/image-to-3d` accepts `multipart/form-data` with an `image` file plus flat form fields that mirror the original Gradio controls.

`POST /generate/text-to-image-to-3d` accepts JSON with:
- `prompt`, optional `negative_prompt`
- `txt2img_seed`, `txt2img_height`, `txt2img_width`, `txt2img_num_inference_steps`, `txt2img_guidance_scale`
- all TRELLIS and postprocess fields from the image route

## Local Run
1. Install the pinned environment:
   ```bash
   python -m pip install -r pre-requirements.txt
   python -m pip install -r requirements.lock
   ```
2. Download pinned model snapshots:
   ```bash
   python -m backend.download_models
   ```
3. Start the API:
   ```bash
   python app.py
   ```

The server binds to `0.0.0.0:8000` by default.

## Important Environment Variables
- `MODEL_ROOT`
- `TRELLIS_MODEL_PATH`
- `TRELLIS_IMAGE_LARGE_PATH`
- `ZIMAGE_MODEL_PATH`
- `TRELLIS_DINOV3_MODEL_PATH`
- `TRELLIS_BIREFNET_MODEL_PATH`
- `RESULTS_DIR`
- `CACHE_DIR`
- `MAX_QUEUE_SIZE`
- `CORS_ALLOW_ORIGINS`
- `LOW_VRAM`
- `ZIMAGE_KEEP_ON_GPU`
- `HIGH_VRAM_THRESHOLD_GB`
- `CLEAN_RESULTS_ON_STARTUP`
- `HOST`
- `PORT`
- `SERVICE_COMMIT`

## Docker
Build:
```bash
docker build --build-arg SERVICE_COMMIT=$(git rev-parse HEAD) -t trellis-backend .
```

Run:
```bash
docker run --gpus all -p 8000:8000 trellis-backend
```

The image downloads pinned model snapshots during build and starts Uvicorn automatically on port `8000`.

By default the backend uses smart VRAM management:
- GPUs below `HIGH_VRAM_THRESHOLD_GB` (default `40`) resolve to `LOW_VRAM=true` and `ZIMAGE_KEEP_ON_GPU=false`
- GPUs at or above the threshold resolve to `LOW_VRAM=false` and `ZIMAGE_KEEP_ON_GPU=true`

You can override either behavior later from deployment environment variables without rebuilding the image by setting `LOW_VRAM=true|false` and/or `ZIMAGE_KEEP_ON_GPU=true|false`. Use `auto` to return to automatic mode.

## Colab Fallback
Use [colab_backend_demo.ipynb](./colab_backend_demo.ipynb) to start the same FastAPI backend in Colab Pro and expose a temporary public URL with `pyngrok`. Set `REPO_URL` in the notebook to the GitHub repo that contains this backend code before using it.

## Frontend Handoff
Use [FRONTEND_INTEGRATION.md](./FRONTEND_INTEGRATION.md) for the complete frontend integration contract, request examples, polling flow, validation rules, and UI guidance.

## Image Build Handoff
Use [IMAGE_BUILD_AND_GHCR_GUIDE.md](./IMAGE_BUILD_AND_GHCR_GUIDE.md) for the full Lightning Studio build, GHCR push, and deployment handoff process.
