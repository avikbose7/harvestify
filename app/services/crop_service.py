from __future__ import annotations

import csv
import json
import logging
import pickle
import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np
import requests
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import InconsistentVersionWarning

from config import Settings
from utils.helpers import ServiceResult, parse_float_field, parse_int_field, sanitize_text


logger = logging.getLogger(__name__)


def parse_optional_float_field(
    form: dict[str, Any],
    field_name: str,
    label: str,
    minimum: float,
    maximum: float,
    errors: list[str],
) -> float | None:
    raw_value = sanitize_text(form.get(field_name))
    if raw_value == "":
        return None
    try:
        parsed = float(raw_value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a number.")
        return None

    if parsed < minimum or parsed > maximum:
        errors.append(f"{label} must be between {minimum:g} and {maximum:g}.")
        return None
    return parsed


@dataclass(frozen=True)
class CropInput:
    nitrogen: int
    phosphorous: int
    potassium: int
    temperature: float | None
    humidity: float | None
    ph: float
    rainfall: float
    state: str
    city: str


@dataclass(frozen=True)
class WeatherLookupResult:
    temperature: float | None
    humidity: float | None
    source: str
    status_message: str
    fallback_reason: str = ""


class CropService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._model_loaded = False
        self._model_error = ""
        self._model_source = ""
        self._india_locations: dict[str, list[str]] | None = None
        self._locations_error = ""

    @property
    def model_status(self) -> dict[str, str | bool]:
        self._load_model()
        return {
            "available": self._model is not None,
            "path": str(self.settings.crop_model_path),
            "error": self._model_error,
            "source": self._model_source,
        }

    @property
    def india_locations(self) -> dict[str, list[str]]:
        if self._india_locations is None:
            self._india_locations = self._load_india_locations()
        return self._india_locations

    @property
    def available_states(self) -> list[str]:
        return list(self.india_locations.keys())

    def parse_form(self, form: dict[str, Any]) -> CropInput | ServiceResult:
        errors: list[str] = []
        nitrogen = parse_int_field(form, "nitrogen", "Nitrogen", 0, 300, errors)
        phosphorous = parse_int_field(form, "phosphorous", "Phosphorous", 0, 300, errors)
        potassium = parse_int_field(form, "pottasium", "Potassium", 0, 300, errors)
        ph = parse_float_field(form, "ph", "pH", 0, 14, errors)
        rainfall = parse_float_field(form, "rainfall", "Rainfall", 0.01, 5000, errors)
        temperature = parse_optional_float_field(form, "temperature", "Temperature", -20, 60, errors)
        humidity = parse_optional_float_field(form, "humidity", "Humidity", 0, 100, errors)
        state, city = self._normalize_location(
            sanitize_text(form.get("state"), 80),
            sanitize_text(form.get("city"), 80),
            errors,
        )

        if not self.settings.weather_api_key:
            if sanitize_text(form.get("temperature")) == "":
                errors.append("Temperature is required when live weather is unavailable.")
            if sanitize_text(form.get("humidity")) == "":
                errors.append("Humidity is required when live weather is unavailable.")

        if errors:
            return ServiceResult(
                "validation_error",
                "Please correct the crop recommendation form.",
                errors=errors,
            )

        return CropInput(
            nitrogen=nitrogen or 0,
            phosphorous=phosphorous or 0,
            potassium=potassium or 0,
            temperature=temperature,
            humidity=humidity,
            ph=ph or 0.0,
            rainfall=rainfall or 0.0,
            state=state,
            city=city,
        )

    def predict(self, crop_input: CropInput) -> ServiceResult:
        model = self._load_model()
        if model is None:
            logger.error("Crop recommendation unavailable: %s", self._model_error or "model not loaded")
            return ServiceResult(
                "model_unavailable",
                "Crop recommendation is temporarily unavailable. Please try again later.",
                errors=[self._model_error] if self._model_error else [],
            )

        weather = self.resolve_weather(crop_input)
        if weather.temperature is None or weather.humidity is None:
            return ServiceResult(
                "validation_error",
                "Temperature and humidity are required when live weather is unavailable.",
                errors=[
                    "Enter manual temperature in degrees C.",
                    "Enter manual humidity in %.",
                    weather.fallback_reason,
                ] if weather.fallback_reason else [
                    "Enter manual temperature in degrees C.",
                    "Enter manual humidity in %.",
                ],
            )

        temperature = weather.temperature
        humidity = weather.humidity
        features = np.array(
            [
                [
                    crop_input.nitrogen,
                    crop_input.phosphorous,
                    crop_input.potassium,
                    temperature,
                    humidity,
                    crop_input.ph,
                    crop_input.rainfall,
                ]
            ]
        )

        try:
            prediction = model.predict(features)[0]
        except Exception as exc:
            return ServiceResult(
                "prediction_error",
                "Crop prediction could not be completed.",
                errors=[str(exc)],
            )

        return ServiceResult(
            "success",
            "Crop recommendation completed.",
            data={
                "prediction": str(prediction),
                "temperature": round(float(temperature), 2),
                "humidity": round(float(humidity), 2),
                "state": crop_input.state,
                "city": crop_input.city,
                "weather_query": self.weather_query(crop_input),
                "weather_source": weather.source,
                "weather_status_message": weather.status_message,
                "weather_fallback_reason": weather.fallback_reason,
            },
        )

    def resolve_weather(self, crop_input: CropInput) -> WeatherLookupResult:
        if self.settings.weather_api_key:
            weather = self.fetch_weather(self.weather_query(crop_input))
            if weather.temperature is not None and weather.humidity is not None:
                return weather
            if crop_input.temperature is not None and crop_input.humidity is not None:
                return WeatherLookupResult(
                    crop_input.temperature,
                    crop_input.humidity,
                    "manual_fallback",
                    "Weather API failed, using manual values instead",
                    weather.fallback_reason,
                )
            return weather

        if crop_input.temperature is not None and crop_input.humidity is not None:
            logger.info("Weather API key missing; using manual weather values.")
            return WeatherLookupResult(
                crop_input.temperature,
                crop_input.humidity,
                "manual",
                "Using manual temperature and humidity",
                "OPENWEATHER_API_KEY is not configured.",
            )

        return WeatherLookupResult(
            None,
            None,
            "manual_required",
            "Using manual temperature and humidity",
            "OPENWEATHER_API_KEY is not configured and manual values were not provided.",
        )

    def weather_query(self, crop_input: CropInput) -> str:
        return f"{crop_input.city}, {crop_input.state}, India"

    def fetch_weather(self, location_query: str) -> WeatherLookupResult:
        if not self.settings.weather_api_key:
            return WeatherLookupResult(
                None,
                None,
                "manual_required",
                "Using manual temperature and humidity",
                "OPENWEATHER_API_KEY is not configured.",
            )

        params = {"appid": self.settings.weather_api_key, "q": location_query}
        try:
            response = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params=params,
                timeout=self.settings.weather_timeout_seconds,
            )
            logger.info(
                "OpenWeather response status=%s city=%s",
                response.status_code,
                location_query,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout:
            reason = "OpenWeather request timed out."
            logger.warning("Weather fallback for city=%s reason=%s", location_query, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)
        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else "unknown"
            if status_code == 401:
                reason = "OpenWeather rejected the API key."
            elif status_code == 404:
                reason = "City was not found by OpenWeather."
            else:
                reason = f"OpenWeather returned HTTP {status_code}."
            logger.warning(
                "Weather fallback for city=%s status=%s reason=%s",
                location_query,
                status_code,
                reason,
            )
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)
        except requests.RequestException as exc:
            reason = f"OpenWeather network error: {exc.__class__.__name__}."
            logger.warning("Weather fallback for city=%s reason=%s", location_query, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)
        except ValueError:
            reason = "OpenWeather returned invalid JSON."
            logger.warning("Weather fallback for city=%s reason=%s", location_query, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)

        main = payload.get("main") or {}
        temperature_kelvin = main.get("temp")
        humidity = main.get("humidity")
        if temperature_kelvin is None or humidity is None:
            reason = "OpenWeather response did not include temperature and humidity."
            logger.warning("Weather fallback for city=%s reason=%s", location_query, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)

        return WeatherLookupResult(
            round(float(temperature_kelvin) - 273.15, 2),
            float(humidity),
            "openweather",
            "Using live weather data from OpenWeather",
        )

    def _load_india_locations(self) -> dict[str, list[str]]:
        try:
            with self.settings.india_locations_path.open("r", encoding="utf-8") as locations_file:
                raw_locations = json.load(locations_file)
        except Exception as exc:
            self._locations_error = f"Could not load location dataset: {exc}"
            logger.warning(self._locations_error)
            return {}

        if not isinstance(raw_locations, dict):
            self._locations_error = "Location dataset must be a JSON object keyed by state."
            logger.warning(self._locations_error)
            return {}

        locations: dict[str, list[str]] = {}
        for raw_state, raw_cities in raw_locations.items():
            state = sanitize_text(raw_state, 80)
            if not state or not isinstance(raw_cities, list):
                continue
            cities = [
                sanitize_text(city, 80)
                for city in raw_cities
                if sanitize_text(city, 80)
            ]
            if cities:
                locations[state] = cities

        if not locations:
            self._locations_error = "Location dataset does not contain any usable states or cities."
            logger.warning(self._locations_error)
        else:
            self._locations_error = ""
        return locations

    def _normalize_location(
        self,
        state_value: str,
        city_value: str,
        errors: list[str],
    ) -> tuple[str, str]:
        locations = self.india_locations
        if not locations:
            errors.append("Location options are temporarily unavailable. Please refresh the page.")
            return state_value, city_value

        state = ""
        city = ""
        if not state_value:
            errors.append("Please select your State.")
        else:
            state = next(
                (candidate for candidate in locations if candidate.casefold() == state_value.casefold()),
                "",
            )
            if not state:
                errors.append("Please select a valid State.")

        if not city_value:
            errors.append("Please select an Agricultural City.")
        elif state:
            city = next(
                (
                    candidate
                    for candidate in locations[state]
                    if candidate.casefold() == city_value.casefold()
                ),
                "",
            )
            if not city:
                errors.append("Please select an Agricultural City from the selected State.")

        return state or state_value, city or city_value

    def _load_model(self) -> Any | None:
        if self._model_loaded:
            return self._model

        self._model_loaded = True
        load_errors: list[str] = []

        if self.settings.crop_model_path.exists():
            self._model = self._load_pickle_model(load_errors)
            if self._model is not None:
                return self._model
        else:
            load_errors.append(f"Missing crop model: {self.settings.crop_model_path}")

        self._model = self._train_fallback_model(load_errors)
        if self._model is not None:
            return self._model

        self._model_error = " ".join(load_errors) if load_errors else "Crop model could not be loaded."
        return None

    def _load_pickle_model(self, load_errors: list[str]) -> Any | None:
        try:
            with self.settings.crop_model_path.open("rb") as model_file:
                with warnings.catch_warnings(record=True) as captured_warnings:
                    warnings.simplefilter("always", InconsistentVersionWarning)
                    model = pickle.load(model_file)
        except Exception as exc:
            load_errors.append(
                "Could not load crop pickle. The bundled model was created with an older "
                f"scikit-learn version and may need re-exporting. Details: {exc}"
            )
            return None

        has_version_warning = any(
            issubclass(warning.category, InconsistentVersionWarning)
            for warning in captured_warnings
        )
        if has_version_warning:
            load_errors.append(
                "Bundled crop pickle was created with an older scikit-learn version; "
                "using a freshly trained local fallback model instead."
            )
            return None

        self._model_error = ""
        self._model_source = "pickle"
        return model

    def _train_fallback_model(self, load_errors: list[str]) -> Any | None:
        data_path = self.settings.crop_training_data_path
        if not data_path.exists():
            load_errors.append(f"Missing crop training data: {data_path}")
            return None

        try:
            feature_columns = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
            features: list[list[float]] = []
            labels: list[str] = []
            with data_path.open("r", encoding="utf-8", newline="") as data_file:
                reader = csv.DictReader(data_file)
                missing_columns = [
                    column for column in [*feature_columns, "label"]
                    if column not in (reader.fieldnames or [])
                ]
                if missing_columns:
                    raise ValueError(
                        "Crop training data is missing columns: " + ", ".join(missing_columns)
                    )

                for row in reader:
                    features.append([float(row[column]) for column in feature_columns])
                    labels.append(str(row["label"]))

            if not features or not labels:
                raise ValueError("Crop training data does not contain any rows.")

            model = RandomForestClassifier(
                n_estimators=250,
                random_state=42,
                class_weight="balanced",
                n_jobs=-1,
            )
            model.fit(features, labels)
        except Exception as exc:
            load_errors.append(f"Could not train fallback crop model from CSV. Details: {exc}")
            return None

        self._model_source = "csv_fallback"
        self._model_error = ""
        return model
