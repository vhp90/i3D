import tempfile
import unittest
from pathlib import Path

from PIL import Image

from backend.storage import ArtifactStorage


class StorageTests(unittest.TestCase):
    def test_storage_writes_job_and_preview(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = ArtifactStorage(Path(tmpdir), cleanup_on_startup=False)
            storage.write_job(
                "job-1",
                {
                    "id": "job-1",
                    "status": "queued",
                    "created_at": "2026-03-11T00:00:00Z",
                },
            )
            storage.save_preview("job-1", Image.new("RGB", (8, 8), color="white"))

            self.assertTrue(storage.job_json_path("job-1").exists())
            self.assertTrue(storage.preview_path("job-1").exists())


if __name__ == "__main__":
    unittest.main()
