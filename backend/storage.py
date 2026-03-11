from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import shutil
from typing import Any

from PIL import Image


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Unsupported JSON value: {type(value)!r}")


class ArtifactStorage:
    def __init__(self, root: Path, cleanup_on_startup: bool = True):
        self.root = root
        if cleanup_on_startup and root.exists():
            shutil.rmtree(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def job_dir(self, job_id: str) -> Path:
        return self.root / job_id

    def ensure_job_dir(self, job_id: str) -> Path:
        job_dir = self.job_dir(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)
        return job_dir

    def job_json_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "job.json"

    def preview_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "preview.png"

    def glb_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "output.glb"

    def write_job(self, job_id: str, record: dict[str, Any]) -> None:
        self.ensure_job_dir(job_id)
        path = self.job_json_path(job_id)
        tmp_path = path.with_suffix(".tmp")
        with tmp_path.open("w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2, default=_json_default)
        tmp_path.replace(path)

    def read_job(self, job_id: str) -> dict[str, Any] | None:
        path = self.job_json_path(job_id)
        if not path.exists():
            return None
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def save_preview(self, job_id: str, image: Image.Image) -> Path:
        path = self.preview_path(job_id)
        self.ensure_job_dir(job_id)
        image.save(path, format="PNG")
        return path
