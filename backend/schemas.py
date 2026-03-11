from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


MAX_SEED = 2_147_483_647


class TrellisRequestBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    seed: int = Field(default=0, ge=0, le=MAX_SEED)
    randomize_seed: bool = True
    preprocess_image: bool = True
    resolution: Literal["512", "1024", "1536"] = "1024"
    decimation_target: int = Field(default=150_000, ge=50_000, le=500_000)
    texture_size: int = Field(default=1024, ge=512, le=4096)
    ss_guidance_strength: float = Field(default=7.5, ge=1.0, le=10.0)
    ss_guidance_rescale: float = Field(default=0.7, ge=0.0, le=1.0)
    ss_sampling_steps: int = Field(default=12, ge=1, le=50)
    ss_rescale_t: float = Field(default=5.0, ge=1.0, le=6.0)
    shape_guidance: float = Field(default=7.5, ge=1.0, le=10.0)
    shape_rescale: float = Field(default=0.5, ge=0.0, le=1.0)
    shape_steps: int = Field(default=12, ge=1, le=50)
    shape_rescale_t: float = Field(default=3.0, ge=1.0, le=6.0)
    tex_guidance: float = Field(default=1.0, ge=0.0, le=10.0)
    tex_rescale: float = Field(default=0.0, ge=0.0, le=1.0)
    tex_steps: int = Field(default=12, ge=1, le=50)
    tex_rescale_t: float = Field(default=3.0, ge=1.0, le=6.0)
    remesh: bool = True
    remesh_band: int = Field(default=1, ge=0, le=16)
    remesh_project: int = Field(default=0, ge=0, le=16)

    @field_validator("texture_size")
    @classmethod
    def validate_texture_size(cls, value: int) -> int:
        if value % 512 != 0:
            raise ValueError("texture_size must be a multiple of 512")
        return value


class ImageTo3DRequest(TrellisRequestBase):
    pass


class TextToImageTo3DRequest(TrellisRequestBase):
    prompt: str
    negative_prompt: str | None = None
    txt2img_seed: int = Field(default=42, ge=0, le=MAX_SEED)
    txt2img_height: int = Field(default=1024, ge=256, le=2048)
    txt2img_width: int = Field(default=1024, ge=256, le=2048)
    txt2img_num_inference_steps: int = Field(default=9, ge=1, le=50)
    txt2img_guidance_scale: float = Field(default=0.0, ge=0.0, le=20.0)

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must not be empty")
        return value

    @field_validator("txt2img_height", "txt2img_width")
    @classmethod
    def validate_image_dims(cls, value: int) -> int:
        if value % 64 != 0:
            raise ValueError("txt2img image dimensions must be divisible by 64")
        return value


class ArtifactUrls(BaseModel):
    glb: str | None = None
    preview_image: str | None = None


class HealthResponse(BaseModel):
    status: str
    gpu_available: bool
    models_loaded: bool
    queue_depth: int
    service_commit: str
    gpu_total_vram_gb: float | None = None
    resolved_low_vram: bool | None = None
    resolved_zimage_keep_on_gpu: bool | None = None
    startup_error: str | None = None


class JobAcceptedResponse(BaseModel):
    job_id: str
    status: Literal["queued"]


class JobResultResponse(BaseModel):
    id: str
    kind: Literal["image_to_3d", "text_to_image_to_3d"]
    status: Literal["queued", "running", "succeeded", "failed"]
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    submitted_params: dict[str, Any]
    resolved_params: dict[str, Any] | None = None
    resolved_seeds: dict[str, int] | None = None
    error: str | None = None
    artifacts: ArtifactUrls | None = None
