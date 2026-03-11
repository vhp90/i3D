from __future__ import annotations

from contextlib import asynccontextmanager
from io import BytesIO
import asyncio
import logging

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from .jobs import JobManager, QueueFullError
from .model_manager import ModelManager
from .schemas import (
    ArtifactUrls,
    HealthResponse,
    ImageTo3DRequest,
    JobAcceptedResponse,
    JobResultResponse,
    TextToImageTo3DRequest,
)
from .settings import get_settings
from .storage import ArtifactStorage


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _build_image_request(
    seed: int,
    randomize_seed: bool,
    preprocess_image: bool,
    resolution: str,
    decimation_target: int,
    texture_size: int,
    ss_guidance_strength: float,
    ss_guidance_rescale: float,
    ss_sampling_steps: int,
    ss_rescale_t: float,
    shape_guidance: float,
    shape_rescale: float,
    shape_steps: int,
    shape_rescale_t: float,
    tex_guidance: float,
    tex_rescale: float,
    tex_steps: int,
    tex_rescale_t: float,
    remesh: bool,
    remesh_band: int,
    remesh_project: int,
) -> ImageTo3DRequest:
    return ImageTo3DRequest(
        seed=seed,
        randomize_seed=randomize_seed,
        preprocess_image=preprocess_image,
        resolution=resolution,
        decimation_target=decimation_target,
        texture_size=texture_size,
        ss_guidance_strength=ss_guidance_strength,
        ss_guidance_rescale=ss_guidance_rescale,
        ss_sampling_steps=ss_sampling_steps,
        ss_rescale_t=ss_rescale_t,
        shape_guidance=shape_guidance,
        shape_rescale=shape_rescale,
        shape_steps=shape_steps,
        shape_rescale_t=shape_rescale_t,
        tex_guidance=tex_guidance,
        tex_rescale=tex_rescale,
        tex_steps=tex_steps,
        tex_rescale_t=tex_rescale_t,
        remesh=remesh,
        remesh_band=remesh_band,
        remesh_project=remesh_project,
    )


async def _validate_image_bytes(image_bytes: bytes) -> None:
    try:
        image = Image.open(BytesIO(image_bytes))
        image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=422, detail="Uploaded file is not a valid image.") from exc


def _require_models_ready(request: Request) -> None:
    model_manager: ModelManager = request.app.state.model_manager
    if not model_manager.models_loaded:
        raise HTTPException(
            status_code=503,
            detail=model_manager.load_error or "Models are not loaded.",
        )


def _get_job_manager(request: Request) -> JobManager:
    return request.app.state.job_manager


def _get_storage(request: Request) -> ArtifactStorage:
    return request.app.state.storage


def _artifact_urls(request: Request, job_id: str) -> ArtifactUrls | None:
    storage = _get_storage(request)
    preview_exists = storage.preview_path(job_id).exists()
    glb_exists = storage.glb_path(job_id).exists()
    if not preview_exists and not glb_exists:
        return None
    return ArtifactUrls(
        glb=str(request.url_for("download_glb", job_id=job_id)) if glb_exists else None,
        preview_image=(
            str(request.url_for("download_preview_image", job_id=job_id)) if preview_exists else None
        ),
    )


def _build_health_response(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    model_manager = request.app.state.model_manager
    job_manager = request.app.state.job_manager
    return HealthResponse(
        status="ok" if model_manager.models_loaded else "error",
        gpu_available=model_manager.gpu_available,
        models_loaded=model_manager.models_loaded,
        queue_depth=job_manager.queue_depth,
        service_commit=settings.service_commit,
        gpu_total_vram_gb=model_manager.gpu_total_vram_gb,
        resolved_low_vram=model_manager.resolved_low_vram if model_manager.gpu_available else None,
        resolved_zimage_keep_on_gpu=(
            model_manager.resolved_zimage_keep_on_gpu if model_manager.gpu_available else None
        ),
        startup_error=model_manager.load_error,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    storage = ArtifactStorage(settings.results_dir, settings.cleanup_results_on_startup)
    model_manager = ModelManager(settings)
    await asyncio.to_thread(model_manager.startup)
    job_manager = JobManager(
        storage=storage,
        model_manager=model_manager,
        max_queue_size=settings.max_queue_size,
        max_seed=settings.max_seed,
    )
    await job_manager.start()

    app.state.settings = settings
    app.state.storage = storage
    app.state.model_manager = model_manager
    app.state.job_manager = job_manager
    yield
    await job_manager.stop()


app = FastAPI(title="TRELLIS.2 Backend Demo Engine", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_allow_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=HealthResponse, include_in_schema=False)
@app.get("/health", response_model=HealthResponse)
async def health(request: Request, response: Response) -> HealthResponse:
    payload = _build_health_response(request)
    response.status_code = 200 if payload.models_loaded else 503
    return payload


@app.post("/generate/image-to-3d", response_model=JobAcceptedResponse)
async def generate_image_to_3d(
    request: Request,
    image: UploadFile = File(...),
    seed: int = Form(0),
    randomize_seed: bool = Form(True),
    preprocess_image: bool = Form(True),
    resolution: str = Form("1024"),
    decimation_target: int = Form(150_000),
    texture_size: int = Form(1024),
    ss_guidance_strength: float = Form(7.5),
    ss_guidance_rescale: float = Form(0.7),
    ss_sampling_steps: int = Form(12),
    ss_rescale_t: float = Form(5.0),
    shape_guidance: float = Form(7.5),
    shape_rescale: float = Form(0.5),
    shape_steps: int = Form(12),
    shape_rescale_t: float = Form(3.0),
    tex_guidance: float = Form(1.0),
    tex_rescale: float = Form(0.0),
    tex_steps: int = Form(12),
    tex_rescale_t: float = Form(3.0),
    remesh: bool = Form(True),
    remesh_band: int = Form(1),
    remesh_project: int = Form(0),
) -> JobAcceptedResponse:
    _require_models_ready(request)
    try:
        params = _build_image_request(
            seed,
            randomize_seed,
            preprocess_image,
            resolution,
            decimation_target,
            texture_size,
            ss_guidance_strength,
            ss_guidance_rescale,
            ss_sampling_steps,
            ss_rescale_t,
            shape_guidance,
            shape_rescale,
            shape_steps,
            shape_rescale_t,
            tex_guidance,
            tex_rescale,
            tex_steps,
            tex_rescale_t,
            remesh,
            remesh_band,
            remesh_project,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=422, detail="Image upload is empty.")
    await _validate_image_bytes(image_bytes)
    try:
        job_id = await _get_job_manager(request).submit_image_job(params, image_bytes)
    except QueueFullError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return JobAcceptedResponse(job_id=job_id, status="queued")


@app.post("/generate/text-to-image-to-3d", response_model=JobAcceptedResponse)
async def generate_text_to_image_to_3d(
    request: Request,
    payload: TextToImageTo3DRequest,
) -> JobAcceptedResponse:
    _require_models_ready(request)
    try:
        job_id = await _get_job_manager(request).submit_text_job(payload)
    except QueueFullError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return JobAcceptedResponse(job_id=job_id, status="queued")


@app.get("/result/{job_id}", response_model=JobResultResponse)
async def get_result(job_id: str, request: Request) -> JobResultResponse:
    record = _get_job_manager(request).get_job(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Unknown job id.")
    record["artifacts"] = _artifact_urls(request, job_id)
    return JobResultResponse(**record)


@app.get("/result/{job_id}/glb", name="download_glb")
async def download_glb(job_id: str, request: Request) -> FileResponse:
    path = _get_storage(request).glb_path(job_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="GLB artifact is not available.")
    return FileResponse(path, media_type="model/gltf-binary", filename=f"{job_id}.glb")


@app.get("/result/{job_id}/preview-image", name="download_preview_image")
async def download_preview_image(job_id: str, request: Request) -> FileResponse:
    path = _get_storage(request).preview_path(job_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Preview image is not available.")
    return FileResponse(path, media_type="image/png", filename=f"{job_id}.png")
