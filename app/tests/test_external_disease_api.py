from __future__ import annotations

import unittest
from io import BytesIO
from typing import Any

from PIL import Image

from config import load_settings
from services.external_disease_api import CropHealthApiClient, normalize_crop_health_response
from utils.image_validation import ImageValidationResult


class FakeResponse:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict[str, Any]:
        return self._payload


class FakeSession:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.last_headers: dict[str, str] = {}
        self.last_payload: dict[str, Any] = {}

    def post(
        self,
        url: str,
        json: dict[str, Any],
        headers: dict[str, str],
        timeout: float,
    ) -> FakeResponse:
        self.last_headers = headers
        self.last_payload = json
        return self.response


class ExternalDiseaseApiTest(unittest.TestCase):
    def test_parser_normalizes_crop_health_response(self) -> None:
        prediction = normalize_crop_health_response(
            {
                "result": {
                    "crop": {
                        "suggestions": [
                            {"name": "Tomato", "probability": 0.93},
                        ]
                    },
                    "disease": {
                        "suggestions": [
                            {
                                "name": "Late blight",
                                "probability": 0.91,
                                "details": {
                                    "crop": {"name": "Tomato"},
                                    "description": "Water-soaked lesions and rapid leaf collapse.",
                                    "symptoms": ["Brown lesions", "Yellow halo"],
                                    "chemical_treatment": ["Use locally registered fungicide after confirmation."],
                                    "prevention": ["Avoid wet foliage late in the day."],
                                    "severity": "high",
                                },
                            },
                            {"name": "Early blight", "probability": 0.07},
                        ]
                    },
                }
            }
        )

        self.assertIsNotNone(prediction)
        assert prediction is not None
        self.assertEqual(prediction.crop_detected, "Tomato")
        self.assertEqual(prediction.problem_type, "Disease")
        self.assertEqual(prediction.diagnosis, "Late Blight")
        self.assertEqual(prediction.confidence, 0.91)
        self.assertEqual(prediction.top_predictions[0]["confidence"], 91.0)

    def test_client_uses_api_when_key_and_confident_response_are_available(self) -> None:
        settings = load_settings()
        object.__setattr__(settings, "crop_health_api_key", "test-key")
        object.__setattr__(settings, "crop_health_api_url", "https://example.test/crop-health")
        object.__setattr__(settings, "crop_health_api_min_confidence", 0.70)

        session = FakeSession(
            FakeResponse(
                200,
                {
                    "result": {
                        "crop": {"suggestions": [{"name": "Grape", "probability": 0.95}]},
                        "disease": {
                            "suggestions": [
                                {
                                    "name": "Black rot",
                                    "probability": 0.88,
                                    "details": {"crop": {"name": "Grape"}},
                                }
                            ]
                        },
                    }
                },
            )
        )
        client = CropHealthApiClient(settings, session=session)
        image = Image.new("RGB", (224, 224), (20, 120, 20))
        result = client.predict(
            ImageValidationResult(
                status="success",
                message="",
                label="plant_leaf",
                confidence=0.99,
                image=image,
                metrics={},
            )
        )

        self.assertIsNotNone(result)
        assert result is not None
        payload = result.to_dict()
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["crop_detected"], "Grape")
        self.assertEqual(payload["diagnosis"], "Black Rot")
        self.assertIn("images", session.last_payload)
        self.assertEqual(session.last_headers["Api-Key"], "test-key")

    def test_client_falls_back_when_api_confidence_is_low(self) -> None:
        settings = load_settings()
        object.__setattr__(settings, "crop_health_api_key", "test-key")
        object.__setattr__(settings, "crop_health_api_url", "https://example.test/crop-health")
        object.__setattr__(settings, "crop_health_api_min_confidence", 0.70)

        session = FakeSession(
            FakeResponse(
                200,
                {
                    "result": {
                        "disease": {
                            "suggestions": [
                                {"name": "Unknown spot", "probability": 0.41},
                            ]
                        }
                    }
                },
            )
        )
        client = CropHealthApiClient(settings, session=session)
        image = Image.open(BytesIO(make_png_bytes())).convert("RGB")
        result = client.predict(
            ImageValidationResult(
                status="success",
                message="",
                label="plant_leaf",
                confidence=0.99,
                image=image,
                metrics={},
            )
        )

        self.assertIsNone(result)


def make_png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (32, 32), (40, 130, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


if __name__ == "__main__":
    unittest.main()
