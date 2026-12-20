from __future__ import annotations

import unittest

from app import create_app


class DiseaseFrontendTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = create_app().test_client()

    def test_disease_page_has_interactive_upload_and_camera_controls(self) -> None:
        response = self.client.get("/disease-predict")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("data-upload-zone", html)
        self.assertIn("Drag and drop a leaf image here", html)
        self.assertIn("data-camera-capture", html)
        self.assertIn("data-camera-retake", html)
        self.assertIn("data-camera-use", html)
        self.assertIn("data-clear-image", html)
        self.assertNotIn("Camera access works only on HTTPS", html)
        self.assertNotIn("localhost", html)
        self.assertNotIn("127.0.0.1", html)

    def test_predict_without_image_returns_validation_message(self) -> None:
        response = self.client.post("/disease-predict", data={})
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please upload only a clear plant or leaf image", html)


if __name__ == "__main__":
    unittest.main()
