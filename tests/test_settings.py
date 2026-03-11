import os
import unittest
from unittest.mock import patch

from backend.model_manager import ModelManager
from backend.settings import get_settings


class SettingsTests(unittest.TestCase):
    def tearDown(self):
        for name in ("LOW_VRAM", "ZIMAGE_KEEP_ON_GPU", "HIGH_VRAM_THRESHOLD_GB"):
            os.environ.pop(name, None)
        get_settings.cache_clear()

    def test_auto_defaults_leave_policy_unresolved_until_runtime(self):
        get_settings.cache_clear()
        settings = get_settings()
        self.assertIsNone(settings.low_vram)
        self.assertIsNone(settings.zimage_keep_on_gpu)
        self.assertEqual(settings.high_vram_threshold_gb, 40)
        self.assertEqual(settings.zimage_model_path.name, "Z-Image-Turbo-BF16")

    def test_env_can_override_vram_residency(self):
        os.environ["LOW_VRAM"] = "false"
        os.environ["ZIMAGE_KEEP_ON_GPU"] = "true"
        get_settings.cache_clear()
        settings = get_settings()
        self.assertFalse(settings.low_vram)
        self.assertTrue(settings.zimage_keep_on_gpu)

    def test_auto_policy_uses_l4_friendly_mode_below_threshold(self):
        get_settings.cache_clear()
        manager = ModelManager(get_settings())
        with patch.object(manager, "_detect_gpu_total_vram_gb", return_value=24.0):
            low_vram, zimage_keep_on_gpu = manager._resolve_vram_policy()
        self.assertTrue(low_vram)
        self.assertFalse(zimage_keep_on_gpu)

    def test_auto_policy_uses_fast_mode_at_or_above_threshold(self):
        get_settings.cache_clear()
        manager = ModelManager(get_settings())
        with patch.object(manager, "_detect_gpu_total_vram_gb", return_value=48.0):
            low_vram, zimage_keep_on_gpu = manager._resolve_vram_policy()
        self.assertFalse(low_vram)
        self.assertTrue(zimage_keep_on_gpu)


if __name__ == "__main__":
    unittest.main()
