from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os
import shutil
import subprocess

from .version import SERVICE_COMMIT


REPO_ROOT = Path(__file__).resolve().parent.parent
BUNDLED_AUTOTUNE_CACHE = REPO_ROOT / "autotune_cache.json"


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_optional_bool(name: str) -> bool | None:
    value = os.getenv(name)
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized in {"", "auto"}:
        return None
    return normalized in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    return int(value)


def _env_path(name: str, default: Path) -> Path:
    value = os.getenv(name)
    if value is None:
        return default
    return Path(value)


def _env_csv(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    value = os.getenv(name)
    if value is None:
        return default
    parts = [item.strip() for item in value.split(",")]
    return tuple(item for item in parts if item)


def detect_service_commit(default: str = SERVICE_COMMIT) -> str:
    env_commit = os.getenv("SERVICE_COMMIT")
    if env_commit:
        return env_commit
    if not (REPO_ROOT / ".git").exists():
        return default
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=True,
            text=True,
        )
    except Exception:
        return default
    commit = result.stdout.strip()
    return commit or default


@dataclass(frozen=True)
class Settings:
    service_commit: str
    host: str
    port: int
    results_dir: Path
    cache_dir: Path
    max_queue_size: int
    cleanup_results_on_startup: bool
    cors_allow_origins: tuple[str, ...]
    low_vram: bool | None
    zimage_keep_on_gpu: bool | None
    high_vram_threshold_gb: int
    attn_backend: str
    flex_gemm_verbose: bool
    model_root: Path
    trellis_model_path: Path
    trellis_image_large_path: Path
    zimage_model_path: Path
    trellis_dinov3_model_path: Path
    trellis_birefnet_model_path: Path
    mesh_simplify_target: int
    max_seed: int = 2_147_483_647


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    model_root = _env_path("MODEL_ROOT", Path("/opt/models"))
    low_vram = _env_optional_bool("LOW_VRAM")
    zimage_keep_on_gpu = _env_optional_bool("ZIMAGE_KEEP_ON_GPU")
    return Settings(
        service_commit=detect_service_commit(),
        host=os.getenv("HOST", "0.0.0.0"),
        port=_env_int("PORT", 8000),
        results_dir=_env_path("RESULTS_DIR", Path("/data/jobs")),
        cache_dir=_env_path("CACHE_DIR", Path("/data/cache")),
        max_queue_size=max(1, _env_int("MAX_QUEUE_SIZE", 4)),
        cleanup_results_on_startup=_env_bool("CLEAN_RESULTS_ON_STARTUP", True),
        cors_allow_origins=_env_csv("CORS_ALLOW_ORIGINS", ("*",)),
        low_vram=low_vram,
        zimage_keep_on_gpu=zimage_keep_on_gpu,
        high_vram_threshold_gb=_env_int("HIGH_VRAM_THRESHOLD_GB", 40),
        attn_backend=os.getenv("ATTN_BACKEND", "flash_attn_3"),
        flex_gemm_verbose=_env_bool("FLEX_GEMM_AUTOTUNER_VERBOSE", False),
        model_root=model_root,
        trellis_model_path=_env_path("TRELLIS_MODEL_PATH", model_root / "TRELLIS.2-4B"),
        trellis_image_large_path=_env_path("TRELLIS_IMAGE_LARGE_PATH", model_root / "TRELLIS-image-large"),
        zimage_model_path=_env_path("ZIMAGE_MODEL_PATH", model_root / "Z-Image-Turbo-BF16"),
        trellis_dinov3_model_path=_env_path(
            "TRELLIS_DINOV3_MODEL_PATH",
            model_root / "dinov3-vitl16-pretrain-lvd1689m",
        ),
        trellis_birefnet_model_path=_env_path("TRELLIS_BIREFNET_MODEL_PATH", model_root / "RMBG-2.0"),
        mesh_simplify_target=_env_int("MESH_SIMPLIFY_TARGET", 1_000_000),
    )


def ensure_runtime_dirs(settings: Settings) -> None:
    settings.results_dir.mkdir(parents=True, exist_ok=True)
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    (settings.cache_dir / "hf").mkdir(parents=True, exist_ok=True)


def apply_runtime_environment(settings: Settings) -> None:
    ensure_runtime_dirs(settings)
    autotune_cache_target = settings.cache_dir / "autotune_cache.json"
    if BUNDLED_AUTOTUNE_CACHE.exists() and not autotune_cache_target.exists():
        shutil.copyfile(BUNDLED_AUTOTUNE_CACHE, autotune_cache_target)

    os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    os.environ["ATTN_BACKEND"] = settings.attn_backend
    os.environ["FLEX_GEMM_AUTOTUNE_CACHE_PATH"] = str(autotune_cache_target)
    os.environ["FLEX_GEMM_AUTOTUNER_VERBOSE"] = "1" if settings.flex_gemm_verbose else "0"
    os.environ.setdefault("HF_HOME", str(settings.cache_dir / "hf"))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(settings.cache_dir / "hf"))
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("DIFFUSERS_OFFLINE", "1")
    os.environ["TRELLIS_MODEL_PATH"] = str(settings.trellis_model_path)
    os.environ["TRELLIS_IMAGE_LARGE_PATH"] = str(settings.trellis_image_large_path)
    os.environ["TRELLIS_DINOV3_MODEL_PATH"] = str(settings.trellis_dinov3_model_path)
    os.environ["TRELLIS_BIREFNET_MODEL_PATH"] = str(settings.trellis_birefnet_model_path)
