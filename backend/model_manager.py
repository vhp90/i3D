from __future__ import annotations

import gc
import logging
from pathlib import Path
from typing import Any

from PIL import Image
import torch

from .schemas import ImageTo3DRequest, TextToImageTo3DRequest
from .settings import Settings, apply_runtime_environment


logger = logging.getLogger(__name__)


class ModelManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.z_pipe = None
        self.z_pipe_device = torch.device("cpu")
        self.trellis_pipeline = None
        self.gpu_total_vram_gb: float | None = None
        self.resolved_low_vram = True
        self.resolved_zimage_keep_on_gpu = False
        self.models_loaded = False
        self.load_error: str | None = None

    @property
    def gpu_available(self) -> bool:
        return self.device.type == "cuda"

    def _detect_gpu_total_vram_gb(self) -> float | None:
        if not self.gpu_available:
            return None
        properties = torch.cuda.get_device_properties(self.device)
        return properties.total_memory / (1024 ** 3)

    def _resolve_vram_policy(self) -> tuple[bool, bool]:
        threshold = self.settings.high_vram_threshold_gb
        total_vram_gb = self._detect_gpu_total_vram_gb()
        self.gpu_total_vram_gb = total_vram_gb
        auto_high_vram = total_vram_gb is not None and total_vram_gb >= threshold

        low_vram = self.settings.low_vram
        if low_vram is None:
            low_vram = not auto_high_vram

        zimage_keep_on_gpu = self.settings.zimage_keep_on_gpu
        if zimage_keep_on_gpu is None:
            zimage_keep_on_gpu = auto_high_vram and not low_vram

        return low_vram, zimage_keep_on_gpu

    def startup(self) -> None:
        apply_runtime_environment(self.settings)
        if not self.gpu_available:
            self.load_error = "CUDA GPU is required for TRELLIS.2 inference."
            logger.error(self.load_error)
            return
        self.resolved_low_vram, self.resolved_zimage_keep_on_gpu = self._resolve_vram_policy()

        try:
            from diffusers import ZImagePipeline
            from trellis2.pipelines import Trellis2ImageTo3DPipeline
        except Exception as exc:
            self.load_error = str(exc)
            logger.exception("Failed to import model dependencies.")
            return

        try:
            self.z_pipe = ZImagePipeline.from_pretrained(
                str(self.settings.zimage_model_path),
                torch_dtype=torch.bfloat16,
                low_cpu_mem_usage=False,
                local_files_only=True,
            )
            if self.resolved_zimage_keep_on_gpu and not self.resolved_low_vram:
                self.z_pipe.to(str(self.device))
                self.z_pipe_device = self.device
            else:
                self.z_pipe.to("cpu")
                self.z_pipe_device = torch.device("cpu")

            self.trellis_pipeline = Trellis2ImageTo3DPipeline.from_pretrained(
                str(self.settings.trellis_model_path)
            )
            self.trellis_pipeline.low_vram = self.resolved_low_vram
            self.trellis_pipeline.to(self.device)
        except Exception as exc:
            self.load_error = str(exc)
            logger.exception("Failed to load local model snapshots.")
            return

        self.models_loaded = True
        self.load_error = None
        logger.info(
            "TRELLIS backend models loaded successfully (gpu_vram_gb=%s, low_vram=%s, zimage_on_gpu=%s).",
            f"{self.gpu_total_vram_gb:.1f}" if self.gpu_total_vram_gb is not None else "unknown",
            self.resolved_low_vram,
            self.z_pipe_device.type == "cuda",
        )

    def ensure_ready(self) -> None:
        if not self.models_loaded or self.z_pipe is None or self.trellis_pipeline is None:
            raise RuntimeError(self.load_error or "Models are not loaded.")

    def prepare_image(self, image: Image.Image, preprocess_image: bool) -> Image.Image:
        self.ensure_ready()
        prepared = image.copy()
        if preprocess_image:
            return self.trellis_pipeline.preprocess_image(prepared)
        if prepared.mode not in {"RGB", "RGBA"}:
            prepared = prepared.convert("RGBA")
        return prepared

    def _set_z_pipe_device(self, device: torch.device) -> None:
        self.ensure_ready()
        if self.z_pipe is None or self.z_pipe_device == device:
            return
        self.z_pipe.to(str(device))
        self.z_pipe_device = device

    def generate_text_to_image(self, params: TextToImageTo3DRequest) -> Image.Image:
        self.ensure_ready()
        target_device = self.device
        should_offload = self.resolved_low_vram or not self.resolved_zimage_keep_on_gpu
        self._set_z_pipe_device(target_device)
        generator = torch.Generator(device=str(target_device)).manual_seed(params.txt2img_seed)
        result = None
        try:
            result = self.z_pipe(
                prompt=params.prompt,
                negative_prompt=params.negative_prompt,
                height=params.txt2img_height,
                width=params.txt2img_width,
                num_inference_steps=params.txt2img_num_inference_steps,
                guidance_scale=params.txt2img_guidance_scale,
                generator=generator,
            )
            image = result.images[0].copy()
            return image
        finally:
            del generator
            if result is not None:
                del result
            if should_offload:
                self._set_z_pipe_device(torch.device("cpu"))
            if torch.cuda.is_available() and torch.cuda.is_initialized():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
            gc.collect()

    def run_trellis(
        self,
        image: Image.Image,
        params: ImageTo3DRequest | TextToImageTo3DRequest,
        output_path: Path,
    ) -> dict[str, Any]:
        self.ensure_ready()
        import o_voxel

        outputs = None
        latents = None
        mesh = None
        glb = None

        pipeline_type = {
            "512": "512",
            "1024": "1024_cascade",
            "1536": "1536_cascade",
        }[params.resolution]

        try:
            outputs, latents = self.trellis_pipeline.run(
                image,
                seed=params.seed,
                preprocess_image=False,
                sparse_structure_sampler_params={
                    "steps": params.ss_sampling_steps,
                    "guidance_strength": params.ss_guidance_strength,
                    "guidance_rescale": params.ss_guidance_rescale,
                    "rescale_t": params.ss_rescale_t,
                },
                shape_slat_sampler_params={
                    "steps": params.shape_steps,
                    "guidance_strength": params.shape_guidance,
                    "guidance_rescale": params.shape_rescale,
                    "rescale_t": params.shape_rescale_t,
                },
                tex_slat_sampler_params={
                    "steps": params.tex_steps,
                    "guidance_strength": params.tex_guidance,
                    "guidance_rescale": params.tex_rescale,
                    "rescale_t": params.tex_rescale_t,
                },
                pipeline_type=pipeline_type,
                return_latent=True,
            )

            mesh = outputs[0]
            mesh.simplify(self.settings.mesh_simplify_target)
            grid_size = latents[2]

            glb_kwargs = {
                "vertices": mesh.vertices,
                "faces": mesh.faces,
                "attr_volume": mesh.attrs,
                "coords": mesh.coords,
                "attr_layout": self.trellis_pipeline.pbr_attr_layout,
                "grid_size": grid_size,
                "aabb": [[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
                "decimation_target": params.decimation_target,
                "texture_size": params.texture_size,
                "remesh_band": params.remesh_band,
                "remesh_project": params.remesh_project,
                "use_tqdm": True,
            }

            remesh_used = params.remesh
            try:
                glb = o_voxel.postprocess.to_glb(
                    **glb_kwargs,
                    remesh=params.remesh,
                )
            except RuntimeError:
                if not params.remesh:
                    raise
                remesh_used = False
                glb = o_voxel.postprocess.to_glb(
                    **glb_kwargs,
                    remesh=False,
                )

            glb.export(str(output_path), extension_webp=False)
            return {"remesh_used": remesh_used}
        finally:
            for value in (glb, mesh, outputs, latents):
                if value is not None:
                    del value
            gc.collect()
            if torch.cuda.is_available() and torch.cuda.is_initialized():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
