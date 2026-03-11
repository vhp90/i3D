import tempfile
import unittest
from pathlib import Path

from PIL import Image

from backend.jobs import JobManager, QueueItem
from backend.schemas import ImageTo3DRequest, TextToImageTo3DRequest
from backend.storage import ArtifactStorage


class FakeModelManager:
    def __init__(self):
        self.settings = type("Settings", (), {"mesh_simplify_target": 1_000_000})()
        self.prepare_calls = []
        self.text_calls = []
        self.trellis_calls = []

    def prepare_image(self, image, preprocess_image):
        self.prepare_calls.append({"size": image.size, "preprocess_image": preprocess_image})
        return image

    def generate_text_to_image(self, params):
        self.text_calls.append(params.model_dump())
        return Image.new("RGB", (params.txt2img_width, params.txt2img_height), color="white")

    def run_trellis(self, image, params, output_path):
        self.trellis_calls.append(
            {
                "size": image.size,
                "params": params.model_dump(),
                "output_path": str(output_path),
            }
        )
        Path(output_path).write_bytes(b"glb")
        return {"remesh_used": params.remesh}


class PipelineParamFlowTests(unittest.TestCase):
    def test_image_job_params_reach_trellis_pipeline(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = ArtifactStorage(Path(tmpdir), cleanup_on_startup=False)
            model_manager = FakeModelManager()
            job_manager = JobManager(storage=storage, model_manager=model_manager, max_queue_size=4, max_seed=100)

            params = ImageTo3DRequest(
                seed=7,
                randomize_seed=False,
                preprocess_image=False,
                resolution="1536",
                decimation_target=200000,
                texture_size=2048,
                ss_guidance_strength=6.5,
                ss_guidance_rescale=0.4,
                ss_sampling_steps=15,
                ss_rescale_t=4.0,
                shape_guidance=6.0,
                shape_rescale=0.3,
                shape_steps=14,
                shape_rescale_t=2.5,
                tex_guidance=1.5,
                tex_rescale=0.2,
                tex_steps=11,
                tex_rescale_t=2.0,
                remesh=False,
                remesh_band=2,
                remesh_project=3,
            )
            item = QueueItem(
                id="image-job",
                kind="image_to_3d",
                params=params,
                image_bytes=self._png_bytes(),
            )
            storage.write_job(
                item.id,
                {
                    "id": item.id,
                    "kind": item.kind,
                    "status": "queued",
                    "created_at": "2026-03-11T00:00:00Z",
                    "started_at": None,
                    "completed_at": None,
                    "submitted_params": params.model_dump(),
                    "resolved_params": None,
                    "resolved_seeds": None,
                    "error": None,
                    "artifacts": {},
                },
            )

            job_manager._process_job(item)

            self.assertEqual(model_manager.prepare_calls[0]["preprocess_image"], False)
            self.assertEqual(model_manager.trellis_calls[0]["params"]["resolution"], "1536")
            self.assertEqual(model_manager.trellis_calls[0]["params"]["texture_size"], 2048)
            self.assertEqual(model_manager.trellis_calls[0]["params"]["remesh"], False)
            self.assertEqual(model_manager.trellis_calls[0]["params"]["remesh_band"], 2)
            self.assertEqual(model_manager.trellis_calls[0]["params"]["remesh_project"], 3)

    def test_text_job_params_reach_zimage_and_trellis_pipeline(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = ArtifactStorage(Path(tmpdir), cleanup_on_startup=False)
            model_manager = FakeModelManager()
            job_manager = JobManager(storage=storage, model_manager=model_manager, max_queue_size=4, max_seed=100)

            params = TextToImageTo3DRequest(
                prompt="A red bicycle",
                negative_prompt="low quality",
                txt2img_seed=99,
                txt2img_height=1024,
                txt2img_width=1024,
                txt2img_num_inference_steps=12,
                txt2img_guidance_scale=1.5,
                seed=11,
                randomize_seed=False,
                preprocess_image=True,
                resolution="1024",
                decimation_target=180000,
                texture_size=1024,
                ss_guidance_strength=8.0,
                ss_guidance_rescale=0.6,
                ss_sampling_steps=13,
                ss_rescale_t=5.5,
                shape_guidance=8.1,
                shape_rescale=0.4,
                shape_steps=13,
                shape_rescale_t=3.5,
                tex_guidance=1.1,
                tex_rescale=0.1,
                tex_steps=10,
                tex_rescale_t=2.5,
                remesh=True,
                remesh_band=1,
                remesh_project=0,
            )
            item = QueueItem(
                id="text-job",
                kind="text_to_image_to_3d",
                params=params,
            )
            storage.write_job(
                item.id,
                {
                    "id": item.id,
                    "kind": item.kind,
                    "status": "queued",
                    "created_at": "2026-03-11T00:00:00Z",
                    "started_at": None,
                    "completed_at": None,
                    "submitted_params": params.model_dump(),
                    "resolved_params": None,
                    "resolved_seeds": None,
                    "error": None,
                    "artifacts": {},
                },
            )

            job_manager._process_job(item)

            self.assertEqual(model_manager.text_calls[0]["prompt"], "A red bicycle")
            self.assertEqual(model_manager.text_calls[0]["negative_prompt"], "low quality")
            self.assertEqual(model_manager.text_calls[0]["txt2img_seed"], 99)
            self.assertEqual(model_manager.text_calls[0]["txt2img_num_inference_steps"], 12)
            self.assertEqual(model_manager.prepare_calls[0]["preprocess_image"], True)
            self.assertEqual(model_manager.trellis_calls[0]["params"]["seed"], 11)
            self.assertEqual(model_manager.trellis_calls[0]["params"]["shape_guidance"], 8.1)

    @staticmethod
    def _png_bytes():
        import io

        image = Image.new("RGB", (8, 8), color="white")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()


if __name__ == "__main__":
    unittest.main()
