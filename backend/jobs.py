from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
import logging
import uuid

from PIL import Image

from .model_manager import ModelManager
from .schemas import ImageTo3DRequest, TextToImageTo3DRequest
from .storage import ArtifactStorage


logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _resolve_seed(seed: int, randomize_seed: bool, max_seed: int) -> int:
    if not randomize_seed:
        return seed
    import numpy as np

    return int(np.random.randint(0, max_seed))


@dataclass
class QueueItem:
    id: str
    kind: str
    params: ImageTo3DRequest | TextToImageTo3DRequest
    image_bytes: bytes | None = None


class QueueFullError(RuntimeError):
    pass


class JobManager:
    def __init__(
        self,
        storage: ArtifactStorage,
        model_manager: ModelManager,
        max_queue_size: int,
        max_seed: int,
    ):
        self.storage = storage
        self.model_manager = model_manager
        self.max_queue_size = max_queue_size
        self.max_seed = max_seed
        self._queue: asyncio.Queue[QueueItem] = asyncio.Queue()
        self._worker_task: asyncio.Task[None] | None = None

    @property
    def queue_depth(self) -> int:
        return self._queue.qsize()

    async def start(self) -> None:
        if self._worker_task is None:
            self._worker_task = asyncio.create_task(self._worker_loop())

    async def stop(self) -> None:
        if self._worker_task is None:
            return
        self._worker_task.cancel()
        try:
            await self._worker_task
        except asyncio.CancelledError:
            pass
        self._worker_task = None

    async def submit_image_job(self, params: ImageTo3DRequest, image_bytes: bytes) -> str:
        return await self._submit_job(
            QueueItem(
                id=uuid.uuid4().hex,
                kind="image_to_3d",
                params=params,
                image_bytes=image_bytes,
            )
        )

    async def submit_text_job(self, params: TextToImageTo3DRequest) -> str:
        return await self._submit_job(
            QueueItem(
                id=uuid.uuid4().hex,
                kind="text_to_image_to_3d",
                params=params,
            )
        )

    async def _submit_job(self, item: QueueItem) -> str:
        if self._queue.qsize() >= self.max_queue_size:
            raise QueueFullError("Generation queue is full. Try again later.")

        record = {
            "id": item.id,
            "kind": item.kind,
            "status": "queued",
            "created_at": _utcnow(),
            "started_at": None,
            "completed_at": None,
            "submitted_params": item.params.model_dump(),
            "resolved_params": None,
            "resolved_seeds": None,
            "error": None,
            "artifacts": {},
        }
        self.storage.write_job(item.id, record)
        await self._queue.put(item)
        return item.id

    def get_job(self, job_id: str) -> dict | None:
        return self.storage.read_job(job_id)

    async def _worker_loop(self) -> None:
        while True:
            item = await self._queue.get()
            try:
                await asyncio.to_thread(self._process_job, item)
            finally:
                self._queue.task_done()

    def _process_job(self, item: QueueItem) -> None:
        record = self.storage.read_job(item.id)
        if record is None:
            return

        record["status"] = "running"
        record["started_at"] = _utcnow()
        self.storage.write_job(item.id, record)

        try:
            if item.kind == "image_to_3d":
                preview_image, resolved_params, resolved_seeds = self._run_image_job(item)
            else:
                preview_image, resolved_params, resolved_seeds = self._run_text_job(item)

            self.storage.save_preview(item.id, preview_image)
            postprocess_meta = self.model_manager.run_trellis(
                preview_image,
                item.params,
                self.storage.glb_path(item.id),
            )
            resolved_params["remesh_used"] = postprocess_meta["remesh_used"]
            resolved_params["mesh_simplify_target"] = self.model_manager.settings.mesh_simplify_target

            record["status"] = "succeeded"
            record["resolved_params"] = resolved_params
            record["resolved_seeds"] = resolved_seeds
            record["artifacts"] = {
                "preview_image": "preview.png",
                "glb": "output.glb",
            }
            record["error"] = None
        except Exception as exc:
            logger.exception("Job %s failed.", item.id)
            record["status"] = "failed"
            record["error"] = str(exc)
        finally:
            record["completed_at"] = _utcnow()
            self.storage.write_job(item.id, record)

    def _run_image_job(
        self, item: QueueItem
    ) -> tuple[Image.Image, dict[str, object], dict[str, int]]:
        image = Image.open(BytesIO(item.image_bytes or b""))
        image.load()
        resolved_seed = _resolve_seed(
            item.params.seed,
            item.params.randomize_seed,
            self.max_seed,
        )
        params = item.params.model_copy(update={"seed": resolved_seed})
        preview_image = self.model_manager.prepare_image(image, params.preprocess_image)
        item.params = params
        return (
            preview_image,
            params.model_dump(),
            {"trellis_seed": resolved_seed},
        )

    def _run_text_job(
        self, item: QueueItem
    ) -> tuple[Image.Image, dict[str, object], dict[str, int]]:
        assert isinstance(item.params, TextToImageTo3DRequest)
        resolved_seed = _resolve_seed(
            item.params.seed,
            item.params.randomize_seed,
            self.max_seed,
        )
        params = item.params.model_copy(update={"seed": resolved_seed})
        generated_image = self.model_manager.generate_text_to_image(params)
        preview_image = self.model_manager.prepare_image(generated_image, params.preprocess_image)
        item.params = params
        return (
            preview_image,
            params.model_dump(),
            {
                "trellis_seed": resolved_seed,
                "txt2img_seed": params.txt2img_seed,
            },
        )
