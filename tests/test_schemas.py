import unittest

from pydantic import ValidationError

from backend.schemas import ImageTo3DRequest, TextToImageTo3DRequest


class SchemaTests(unittest.TestCase):
    def test_image_request_defaults(self):
        payload = ImageTo3DRequest()
        self.assertEqual(payload.resolution, "1024")
        self.assertTrue(payload.randomize_seed)
        self.assertEqual(payload.texture_size, 1024)

    def test_texture_size_must_be_multiple_of_512(self):
        with self.assertRaises(ValidationError):
            ImageTo3DRequest(texture_size=1000)

    def test_prompt_must_not_be_blank(self):
        with self.assertRaises(ValidationError):
            TextToImageTo3DRequest(prompt="   ")


if __name__ == "__main__":
    unittest.main()

