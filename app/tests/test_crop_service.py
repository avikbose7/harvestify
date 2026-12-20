from __future__ import annotations

import unittest
from dataclasses import replace
from typing import Any
from unittest.mock import patch

import requests

from config import load_settings
from services.crop_service import CropInput, CropService
from utils.helpers import ServiceResult


class DummyCropModel:
    def __init__(self) -> None:
        self.features: list[list[float]] | None = None

    def predict(self, features: Any) -> list[str]:
        self.features = features.tolist()
        return ["rice"]


class FakeWeatherResponse:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self) -> dict[str, Any]:
        return self._payload


class CropServiceWeatherTest(unittest.TestCase):
    def make_service(self, api_key: str = "") -> tuple[CropService, DummyCropModel]:
        settings = replace(load_settings(), weather_api_key=api_key, weather_timeout_seconds=0.1)
        service = CropService(settings)
        model = DummyCropModel()
        service._model = model
        service._model_loaded = True
        return service, model

    def crop_input(
        self,
        city: str = "Kolkata",
        state: str = "West Bengal",
        temperature: float | None = 28.0,
        humidity: float | None = 70.0,
    ) -> CropInput:
        return CropInput(
            nitrogen=90,
            phosphorous=42,
            potassium=43,
            temperature=temperature,
            humidity=humidity,
            ph=6.5,
            rainfall=200.0,
            state=state,
            city=city,
        )

    @patch("services.crop_service.requests.get")
    def test_valid_openweather_response_uses_api_values(self, mock_get: Any) -> None:
        service, model = self.make_service("configured-key")
        mock_get.return_value = FakeWeatherResponse(200, {"main": {"temp": 300.15, "humidity": 55}})

        result = service.predict(self.crop_input(temperature=22.0, humidity=40.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "openweather")
        self.assertEqual(result["temperature"], 27.0)
        self.assertEqual(result["humidity"], 55.0)
        self.assertEqual(model.features[0][3], 27.0)
        self.assertEqual(model.features[0][4], 55.0)
        self.assertEqual(mock_get.call_args.kwargs["params"]["q"], "Kolkata, West Bengal, India")

    def test_missing_api_key_uses_manual_weather(self) -> None:
        service, model = self.make_service("")

        result = service.predict(self.crop_input(temperature=31.5, humidity=64.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "manual")
        self.assertEqual(result["temperature"], 31.5)
        self.assertEqual(result["humidity"], 64.0)
        self.assertEqual(model.features[0][3], 31.5)
        self.assertEqual(model.features[0][4], 64.0)

    @patch("services.crop_service.requests.get")
    def test_invalid_city_falls_back_to_manual_values(self, mock_get: Any) -> None:
        service, _ = self.make_service("configured-key")
        mock_get.return_value = FakeWeatherResponse(404, {"message": "city not found"})

        result = service.predict(self.crop_input(city="NotARealCity", temperature=26.0, humidity=60.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "manual_fallback")
        self.assertIn("City was not found", result["weather_fallback_reason"])

    @patch("services.crop_service.requests.get")
    def test_invalid_api_key_falls_back_to_manual_values(self, mock_get: Any) -> None:
        service, _ = self.make_service("bad-key")
        mock_get.return_value = FakeWeatherResponse(401, {"message": "invalid api key"})

        result = service.predict(self.crop_input(temperature=25.0, humidity=58.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "manual_fallback")
        self.assertIn("rejected the API key", result["weather_fallback_reason"])

    @patch("services.crop_service.requests.get")
    def test_weather_timeout_without_manual_values_returns_clear_error(self, mock_get: Any) -> None:
        service, _ = self.make_service("configured-key")
        mock_get.side_effect = requests.Timeout()

        result = service.predict(self.crop_input(temperature=None, humidity=None)).to_dict()

        self.assertEqual(result["status"], "validation_error")
        self.assertIn("Temperature and humidity are required", result["message"])
        self.assertTrue(any("timed out" in error for error in result["errors"]))

    def test_empty_input_fields_return_validation_errors(self) -> None:
        service, _ = self.make_service("")

        result = service.parse_form({})

        self.assertIsInstance(result, ServiceResult)
        self.assertEqual(result.status, "validation_error")
        self.assertGreaterEqual(len(result.errors), 5)

    def test_invalid_ph_value_returns_validation_error(self) -> None:
        service, _ = self.make_service("")

        result = service.parse_form(
            {
                "nitrogen": "90",
                "phosphorous": "42",
                "pottasium": "43",
                "temperature": "28",
                "humidity": "70",
                "ph": "19",
                "rainfall": "200",
                "state": "West Bengal",
                "city": "Kolkata",
            }
        )

        self.assertIsInstance(result, ServiceResult)
        self.assertTrue(any("pH must be between 0 and 14" in error for error in result.errors))

    def test_location_dataset_contains_every_state_and_union_territory(self) -> None:
        service, _ = self.make_service("")
        expected_states = {
            "Andaman & Nicobar Islands",
            "Andhra Pradesh",
            "Arunachal Pradesh",
            "Assam",
            "Bihar",
            "Chandigarh",
            "Chhattisgarh",
            "Dadra & Nagar Haveli and Daman & Diu",
            "Delhi",
            "Goa",
            "Gujarat",
            "Haryana",
            "Himachal Pradesh",
            "Jammu & Kashmir",
            "Jharkhand",
            "Karnataka",
            "Kerala",
            "Ladakh",
            "Lakshadweep",
            "Madhya Pradesh",
            "Maharashtra",
            "Manipur",
            "Meghalaya",
            "Mizoram",
            "Nagaland",
            "Odisha",
            "Puducherry",
            "Punjab",
            "Rajasthan",
            "Sikkim",
            "Tamil Nadu",
            "Telangana",
            "Tripura",
            "Uttar Pradesh",
            "Uttarakhand",
            "West Bengal",
        }

        self.assertEqual(set(service.available_states), expected_states)
        self.assertIn("Midnapore", service.india_locations["West Bengal"])
        self.assertIn("Mandya", service.india_locations["Karnataka"])

    def test_parse_form_accepts_canonical_state_and_city(self) -> None:
        service, _ = self.make_service("")

        parsed = service.parse_form(
            {
                "nitrogen": "90",
                "phosphorous": "42",
                "pottasium": "43",
                "temperature": "28",
                "humidity": "70",
                "ph": "6.5",
                "rainfall": "200",
                "state": "west bengal",
                "city": "kolkata",
            }
        )

        self.assertIsInstance(parsed, CropInput)
        self.assertEqual(parsed.state, "West Bengal")
        self.assertEqual(parsed.city, "Kolkata")
        self.assertEqual(service.weather_query(parsed), "Kolkata, West Bengal, India")

    def test_parse_form_rejects_missing_state_and_city(self) -> None:
        service, _ = self.make_service("")

        result = service.parse_form(
            {
                "nitrogen": "90",
                "phosphorous": "42",
                "pottasium": "43",
                "temperature": "28",
                "humidity": "70",
                "ph": "6.5",
                "rainfall": "200",
            }
        )

        self.assertIsInstance(result, ServiceResult)
        self.assertIn("Please select your State.", result.errors)
        self.assertIn("Please select an Agricultural City.", result.errors)

    def test_parse_form_rejects_city_from_another_state(self) -> None:
        service, _ = self.make_service("")

        result = service.parse_form(
            {
                "nitrogen": "90",
                "phosphorous": "42",
                "pottasium": "43",
                "temperature": "28",
                "humidity": "70",
                "ph": "6.5",
                "rainfall": "200",
                "state": "Punjab",
                "city": "Kolkata",
            }
        )

        self.assertIsInstance(result, ServiceResult)
        self.assertIn("Please select an Agricultural City from the selected State.", result.errors)


if __name__ == "__main__":
    unittest.main()
