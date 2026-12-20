# Harvestify Updated Code - Production Disease Model Pipeline

This file contains the updated code/data including the production EfficientNetV2-B3 disease training pipeline, Grad-CAM integration, production frontend cleanup, location dropdown, and history/mobile navbar fixes.

Generated from: 
C:\Users\avikb\Documents\Codex\2026-06-23\ion\outputs\Harvestify-modernized


## app/app.py

```python
from __future__ import annotations

from typing import Any

from flask import Flask, current_app, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from config import Settings, load_settings
from services.crop_service import CropInput, CropService
from services.disease_service import DiseaseService
from services.fertilizer_service import FertilizerInput, FertilizerService
from utils.helpers import ServiceResult, wants_json_response


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.secret_key,
        MAX_CONTENT_LENGTH=settings.max_upload_bytes,
        SETTINGS=settings,
    )

    crop_service = CropService(settings)
    fertilizer_service = FertilizerService(settings)
    disease_service = DiseaseService(settings)
    app.extensions["harvestify_services"] = {
        "crop": crop_service,
        "fertilizer": fertilizer_service,
        "disease": disease_service,
    }

    @app.context_processor
    def inject_runtime_flags() -> dict[str, bool]:
        return {"debug_mode": settings.debug_mode}

    @app.get("/")
    def home() -> str:
        return render_template(
            "index.html",
            title="Harvestify - Dashboard",
            model_status=model_status(app) if settings.debug_mode else {},
        )

    @app.get("/crop-recommend")
    def crop_recommend() -> str:
        service: CropService = get_service(app, "crop")
        return render_template(
            "crop.html",
            title="Harvestify - Crop Recommendation",
            weather_enabled=bool(settings.weather_api_key),
            locations=service.india_locations,
            states=service.available_states,
        )

    @app.post("/crop-predict")
    def crop_prediction() -> Any:
        service: CropService = get_service(app, "crop")
        parsed = service.parse_form(request.form)
        if isinstance(parsed, ServiceResult):
            return render_result("crop-result.html", parsed, "Harvestify - Crop Recommendation")

        result = service.predict(parsed)
        return render_result("crop-result.html", result, "Harvestify - Crop Recommendation")

    @app.get("/fertilizer")
    def fertilizer_recommendation() -> str:
        service: FertilizerService = get_service(app, "fertilizer")
        return render_template(
            "fertilizer.html",
            title="Harvestify - Fertilizer Suggestion",
            crops=service.available_crops,
            fertilizer_tolerance=settings.fertilizer_tolerance_units,
        )

    @app.post("/fertilizer-predict")
    def fert_recommend() -> Any:
        service: FertilizerService = get_service(app, "fertilizer")
        parsed = service.parse_form(request.form)
        if isinstance(parsed, ServiceResult):
            return render_result("fertilizer-result.html", parsed, "Harvestify - Fertilizer Suggestion")

        result = service.recommend(parsed)
        return render_result("fertilizer-result.html", result, "Harvestify - Fertilizer Suggestion")

    @app.route("/disease-predict", methods=["GET", "POST"])
    def disease_prediction() -> Any:
        if request.method == "GET":
            return render_template(
                "disease.html",
                title="Harvestify - Disease Detection",
                max_upload_mb=settings.max_upload_bytes // (1024 * 1024),
            )

        service: DiseaseService = get_service(app, "disease")
        uploaded_file = request.files.get("file")
        captured_image_data = request.form.get("captured_image_data", "").strip()

        if uploaded_file is not None and uploaded_file.filename:
            result = service.predict_upload(uploaded_file)
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

        if captured_image_data:
            result = service.predict_camera_image(captured_image_data)
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

        if uploaded_file is None or not uploaded_file.filename:
            result = ServiceResult("invalid_image", "Please upload only a clear plant or leaf image.")
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

    @app.get("/health")
    def health() -> Any:
        return jsonify(
            {
                "status": "ok",
                "models": model_status(app),
                "max_upload_bytes": settings.max_upload_bytes,
            }
        )

    @app.errorhandler(404)
    def not_found(error: Exception) -> tuple[str, int]:
        return (
            render_template(
                "error.html",
                title="Page not found",
                status_code=404,
                heading="Page not found",
                message="The page you are looking for does not exist.",
            ),
            404,
        )

    @app.errorhandler(RequestEntityTooLarge)
    def upload_too_large(error: RequestEntityTooLarge) -> Any:
        result = ServiceResult(
            "invalid_image",
            f"Image must be smaller than {settings.max_upload_bytes // (1024 * 1024)} MB.",
            data={"prediction": None},
        )
        return render_result("disease-result.html", result, "Harvestify - Disease Detection", status_code=413)

    @app.errorhandler(500)
    def server_error(error: Exception) -> tuple[str, int]:
        return (
            render_template(
                "error.html",
                title="Server error",
                status_code=500,
                heading="Something went wrong",
                message="The request could not be completed. Please try again.",
            ),
            500,
        )

    return app


def get_service(app: Flask, name: str) -> CropService | FertilizerService | DiseaseService:
    return app.extensions["harvestify_services"][name]


def model_status(app: Flask) -> dict[str, dict[str, str | bool]]:
    services = app.extensions["harvestify_services"]
    return {
        "crop": services["crop"].model_status,
        "fertilizer": services["fertilizer"].data_status,
        "disease": services["disease"].model_status,
    }


def render_result(
    template_name: str,
    result: ServiceResult,
    title: str,
    status_code: int = 200,
) -> Any:
    payload = result.to_dict()
    current_settings: Settings = current_app.config["SETTINGS"]
    if not current_settings.debug_mode:
        payload = production_safe_payload(payload)
    if wants_json_response(request):
        return jsonify(payload), status_code
    return render_template(template_name, title=title, result=payload), status_code


def production_safe_payload(payload: dict[str, Any]) -> dict[str, Any]:
    safe_payload = dict(payload)
    status = str(safe_payload.get("status", ""))
    for key in [
        "weather_status_message",
        "weather_fallback_reason",
        "weather_source",
        "weather_query",
        "model_backend",
        "global_top_prediction",
    ]:
        safe_payload.pop(key, None)

    if status in {"model_unavailable", "prediction_error"}:
        original_message = str(safe_payload.get("message", "")).lower()
        if "crop" in original_message:
            safe_payload["message"] = "Crop recommendation is temporarily unavailable. Please try again later."
        elif "fertilizer" in original_message:
            safe_payload["message"] = "Fertilizer guidance is temporarily unavailable. Please try again later."
        else:
            safe_payload["message"] = "Disease prediction is temporarily unavailable. Please try again later."
        safe_payload.pop("errors", None)
    elif status == "data_unavailable":
        safe_payload["message"] = "This service is temporarily unavailable. Please try again later."
        safe_payload.pop("errors", None)
    elif status != "validation_error":
        safe_payload.pop("errors", None)

    if "errors" in safe_payload:
        safe_payload["errors"] = [
            error
            for error in safe_payload["errors"]
            if not contains_internal_detail(str(error))
        ]
        if not safe_payload["errors"]:
            safe_payload.pop("errors", None)

    return safe_payload


def contains_internal_detail(value: str) -> bool:
    lowered = value.lower()
    internal_markers = [
        "api key",
        "openweather",
        ".env",
        "fallback",
        "legacy",
        "keras",
        "tensorflow",
        "torch",
        "pickle",
        "model file",
        "model:",
        "c:\\",
        "/models/",
        "traceback",
    ]
    return any(marker in lowered for marker in internal_markers)


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["SETTINGS"].debug)

```

## app/config.py

```python
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*args: object, **kwargs: object) -> bool:
        return False


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _path_env(name: str, default: str) -> Path:
    raw_path = Path(os.getenv(name, default))
    if raw_path.is_absolute():
        return raw_path
    return BASE_DIR / raw_path


@dataclass(frozen=True)
class Settings:
    secret_key: str
    debug: bool
    debug_mode: bool
    weather_api_key: str
    weather_timeout_seconds: float
    india_locations_path: Path
    crop_model_path: Path
    crop_training_data_path: Path
    disease_model_path: Path
    disease_keras_model_path: Path
    disease_class_indices_path: Path
    disease_preprocessing_config_path: Path
    disease_warning_confidence_threshold: float
    disease_top3_confidence_threshold: float
    disease_uncertain_confidence_threshold: float
    disease_crop_confidence_threshold: float
    disease_temperature: float
    fertilizer_targets_path: Path
    fertilizer_recommendations_path: Path
    fertilizer_tolerance_units: int
    max_upload_bytes: int
    allowed_image_extensions: set[str]
    plant_confidence_threshold: float
    disease_confidence_threshold: float
    min_image_width: int
    min_image_height: int
    min_blur_score: float
    min_brightness: float
    max_brightness: float
    max_dark_pixel_ratio: float
    max_bright_pixel_ratio: float
    min_visible_plant_ratio: float


def load_settings() -> Settings:
    return Settings(
        secret_key=os.getenv("SECRET_KEY", secrets.token_urlsafe(32)),
        debug=_bool_env("FLASK_DEBUG", False),
        debug_mode=_bool_env("DEBUG_MODE", False),
        weather_api_key=os.getenv("OPENWEATHER_API_KEY", "").strip(),
        weather_timeout_seconds=_float_env("WEATHER_TIMEOUT_SECONDS", 6.0),
        india_locations_path=_path_env("INDIA_LOCATIONS_PATH", "../data/india_locations.json"),
        crop_model_path=_path_env("CROP_MODEL_PATH", "models/RandomForest.pkl"),
        crop_training_data_path=_path_env(
            "CROP_TRAINING_DATA_PATH",
            "../Data-processed/crop_recommendation.csv",
        ),
        disease_model_path=_path_env("DISEASE_MODEL_PATH", "models/plant_disease_model.pth"),
        disease_keras_model_path=_path_env("DISEASE_KERAS_MODEL_PATH", "models/best_model.keras"),
        disease_class_indices_path=_path_env("DISEASE_CLASS_INDICES_PATH", "models/class_indices.json"),
        disease_preprocessing_config_path=_path_env(
            "DISEASE_PREPROCESSING_CONFIG_PATH",
            "models/preprocessing_config.json",
        ),
        disease_warning_confidence_threshold=_float_env("DISEASE_WARNING_CONFIDENCE_THRESHOLD", 0.80),
        disease_top3_confidence_threshold=_float_env("DISEASE_TOP3_CONFIDENCE_THRESHOLD", 0.60),
        disease_uncertain_confidence_threshold=_float_env("DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD", 0.60),
        disease_crop_confidence_threshold=_float_env("DISEASE_CROP_CONFIDENCE_THRESHOLD", 0.55),
        disease_temperature=_float_env("DISEASE_TEMPERATURE", 1.3),
        fertilizer_targets_path=_path_env("FERTILIZER_TARGETS_PATH", "Data/crop_npk_targets.json"),
        fertilizer_recommendations_path=_path_env(
            "FERTILIZER_RECOMMENDATIONS_PATH",
            "Data/fertilizer_recommendations.json",
        ),
        fertilizer_tolerance_units=_int_env("FERTILIZER_TOLERANCE_UNITS", 10),
        max_upload_bytes=_int_env("MAX_UPLOAD_BYTES", 5 * 1024 * 1024),
        allowed_image_extensions={
            extension.strip().lower()
            for extension in os.getenv("ALLOWED_IMAGE_EXTENSIONS", "jpg,jpeg,png,webp").split(",")
            if extension.strip()
        },
        plant_confidence_threshold=_float_env("PLANT_CONFIDENCE_THRESHOLD", 0.80),
        disease_confidence_threshold=_float_env("DISEASE_CONFIDENCE_THRESHOLD", 0.85),
        min_image_width=_int_env("MIN_IMAGE_WIDTH", 224),
        min_image_height=_int_env("MIN_IMAGE_HEIGHT", 224),
        min_blur_score=_float_env("MIN_BLUR_SCORE", 35.0),
        min_brightness=_float_env("MIN_BRIGHTNESS", 35.0),
        max_brightness=_float_env("MAX_BRIGHTNESS", 245.0),
        max_dark_pixel_ratio=_float_env("MAX_DARK_PIXEL_RATIO", 0.72),
        max_bright_pixel_ratio=_float_env("MAX_BRIGHT_PIXEL_RATIO", 0.80),
        min_visible_plant_ratio=_float_env("MIN_VISIBLE_PLANT_RATIO", 0.08),
    )

```

## app/services/crop_service.py

```python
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

```

## app/services/disease_service.py

```python
from __future__ import annotations

import json
import logging
import re
from typing import Any

import numpy as np
from PIL import Image
from werkzeug.datastructures import FileStorage

from config import Settings
from utils.disease import disease_dic
from utils.helpers import ServiceResult, clean_html_text, split_numbered_items
from utils.gradcam import generate_gradcam_data_url
from utils.image_validation import (
    INVALID_IMAGE_MESSAGE,
    ImageValidationResult,
    PLANT_LABELS,
    validate_camera_image_data,
    validate_uploaded_image,
)
from utils.problem_taxonomy import (
    display_crop_name as taxonomy_display_crop_name,
    normalize_crop_name as normalize_problem_crop_name,
    parse_problem_class,
)


logger = logging.getLogger(__name__)

DISEASE_CLASSES = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___healthy",
    "Blueberry___healthy",
    "Cherry_(including_sour)___Powdery_mildew",
    "Cherry_(including_sour)___healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn_(maize)___Common_rust_",
    "Corn_(maize)___Northern_Leaf_Blight",
    "Corn_(maize)___healthy",
    "Grape___Black_rot",
    "Grape___Esca_(Black_Measles)",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
    "Grape___healthy",
    "Orange___Haunglongbing_(Citrus_greening)",
    "Peach___Bacterial_spot",
    "Peach___healthy",
    "Pepper,_bell___Bacterial_spot",
    "Pepper,_bell___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___healthy",
    "Raspberry___healthy",
    "Soybean___healthy",
    "Squash___Powdery_mildew",
    "Strawberry___Leaf_scorch",
    "Strawberry___healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
]

UNCERTAIN_DISEASE_MESSAGE = (
    "Disease could not be identified with enough confidence. Please upload a "
    "clearer leaf image or consult an agriculture expert."
)
LOW_CONFIDENCE_TOP3_MESSAGE = (
    "Disease could not be predicted confidently. Review the top possible matches "
    "and upload a clearer close-up leaf image."
)
WARNING_CONFIDENCE_MESSAGE = (
    "This prediction is plausible but not highly confident. Please verify with a "
    "clearer image or an agriculture expert before applying treatment."
)
UNKNOWN_CROP_MESSAGE = "Unknown crop. Please upload a clearer image."
CROP_DISEASE_MISMATCH_MESSAGE = (
    "Detected crop and top disease candidate do not match. Please upload a clearer "
    "close-up image of a single supported crop leaf."
)


class DiseaseService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._torch: Any | None = None
        self._tensorflow: Any | None = None
        self._model_backend = ""
        self._model_loaded = False
        self._model_error = ""
        self._class_names: list[str] = []
        self._preprocessing_config: dict[str, Any] = {}

    @property
    def model_status(self) -> dict[str, str | bool]:
        self._load_model()
        model_path = (
            self.settings.disease_keras_model_path
            if self._model_backend == "keras"
            else self.settings.disease_model_path
        )
        return {
            "available": self._model is not None,
            "path": str(model_path),
            "backend": self._model_backend or "none",
            "error": self._model_error,
        }

    def predict_upload(self, file: FileStorage) -> ServiceResult:
        validation = validate_uploaded_image(file, self.settings)
        return self._predict_validated_image(validation)

    def predict_camera_image(self, data_url: str) -> ServiceResult:
        validation = validate_camera_image_data(data_url, self.settings)
        return self._predict_validated_image(validation)

    def _predict_validated_image(self, validation: ImageValidationResult) -> ServiceResult:
        if not validation.ok:
            return ServiceResult(
                validation.status,
                validation.message or INVALID_IMAGE_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "diagnosis": "Invalid image",
                    "image_label": validation.label,
                    "image_confidence": round(validation.confidence * 100, 2),
                    "image_quality": validation.metrics or {},
                },
            )

        if validation.label not in PLANT_LABELS or validation.image is None:
            return ServiceResult(
                "invalid_image",
                INVALID_IMAGE_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "diagnosis": "Invalid image",
                    "image_label": validation.label,
                },
            )

        model = self._load_model()
        if model is None:
            logger.error("Disease prediction unavailable: %s", self._model_error or "model not loaded")
            return ServiceResult(
                "model_unavailable",
                "Disease prediction is temporarily unavailable. Please try again later.",
                data={"prediction": None},
                errors=[self._model_error] if self._model_error else [],
            )

        probabilities = self._predict_probabilities(validation.image)
        if probabilities is None or probabilities.size == 0:
            logger.error("Disease prediction unavailable: probability output was empty.")
            return ServiceResult(
                "model_unavailable",
                "Disease prediction is temporarily unavailable. Please try again later.",
                data={"prediction": None},
                errors=[self._model_error] if self._model_error else [],
            )

        temperature = float(self._preprocessing_config.get("temperature", self.settings.disease_temperature))
        probabilities = calibrate_probabilities(probabilities, temperature)
        global_top_predictions = top_predictions_from_probabilities(probabilities, self._class_names, 3)
        if not global_top_predictions:
            return ServiceResult(
                "unknown_prediction",
                UNKNOWN_CROP_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "image_label": validation.label,
                    "image_confidence": round(validation.confidence * 100, 2),
                    "image_quality": validation.metrics or {},
                },
            )

        global_top_prediction = global_top_predictions[0]
        global_problem_type = global_top_prediction["problem_type"]
        crop_candidates = crop_confidences_from_probabilities(probabilities, self._class_names)
        crop_prediction = crop_candidates[0] if crop_candidates else None
        detected_crop = global_top_prediction["crop_detected"]
        crop_confidence = global_top_prediction["confidence"]
        top_predictions = global_top_predictions

        if global_problem_type in {"Disease", "Healthy"}:
            if crop_prediction is None:
                return ServiceResult(
                    "unknown_crop",
                    UNKNOWN_CROP_MESSAGE,
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "top_predictions": global_top_predictions,
                        "top3Predictions": global_top_predictions,
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "image_quality": validation.metrics or {},
                    },
                )

            detected_crop = crop_prediction["crop_detected"]
            crop_confidence = crop_prediction["confidence"]
            if crop_confidence / 100.0 < self.settings.disease_crop_confidence_threshold:
                return ServiceResult(
                    "unknown_crop",
                    UNKNOWN_CROP_MESSAGE,
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "crop_detected": detected_crop,
                        "cropDetected": detected_crop,
                        "crop_confidence": crop_confidence,
                        "cropConfidence": crop_confidence,
                        "crop_candidates": crop_candidates[:3],
                        "top_predictions": global_top_predictions,
                        "top3Predictions": global_top_predictions,
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "imageValidationScore": round(validation.confidence * 100, 2),
                        "image_quality": validation.metrics or {},
                    },
                )

            top_predictions = top_predictions_from_probabilities(
                probabilities,
                self._class_names,
                3,
                crop_filter=detected_crop,
            )
            if not top_predictions:
                return ServiceResult(
                    "unsupported_crop",
                    "Unsupported crop. Please upload an image of a supported crop leaf.",
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "crop_detected": detected_crop,
                        "cropDetected": detected_crop,
                        "crop_confidence": crop_confidence,
                        "cropConfidence": crop_confidence,
                        "crop_candidates": crop_candidates[:3],
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "imageValidationScore": round(validation.confidence * 100, 2),
                    },
                )

            crop_disease_mismatch = normalize_crop_name(global_top_prediction["crop_detected"]) != normalize_crop_name(detected_crop)
            if crop_disease_mismatch:
                common_payload = self._common_prediction_payload(
                    validation,
                    top_predictions[0],
                    top_predictions,
                    crop_candidates[:3],
                    detected_crop,
                    crop_confidence,
                    "low_confidence",
                )
                common_payload["warning"] = CROP_DISEASE_MISMATCH_MESSAGE
                common_payload["warningMessage"] = CROP_DISEASE_MISMATCH_MESSAGE
                common_payload["global_top_prediction"] = global_top_prediction
                return ServiceResult(
                    "low_confidence_prediction",
                    CROP_DISEASE_MISMATCH_MESSAGE,
                    data=common_payload,
                )

        top_prediction = top_predictions[0]
        confidence = top_prediction["confidence"] / 100.0
        confidence_status = confidence_status_for_score(confidence, self.settings)
        common_payload = self._common_prediction_payload(
            validation,
            top_prediction,
            top_predictions,
            crop_candidates[:3],
            detected_crop,
            crop_confidence,
            confidence_status,
        )

        if confidence < self.settings.disease_uncertain_confidence_threshold:
            return ServiceResult(
                "uncertain_prediction",
                UNCERTAIN_DISEASE_MESSAGE,
                data=common_payload,
            )

        if confidence < self.settings.disease_warning_confidence_threshold:
            return ServiceResult(
                "low_confidence_prediction",
                LOW_CONFIDENCE_TOP3_MESSAGE,
                data=common_payload,
            )

        if top_prediction["problem_type"] == "Unknown":
            common_payload["prediction"] = top_prediction["class_name"]
            common_payload["finalPrediction"] = top_prediction["class_name"]
            return ServiceResult(
                "unknown_prediction",
                "The image appears to be unsupported, non-leaf, blurry, or unclear. Please upload a clearer supported crop leaf image.",
                data=common_payload,
            )

        include_explanation = confidence >= self.settings.disease_warning_confidence_threshold
        payload = self._build_prediction_payload(
            top_prediction["class_name"],
            confidence,
            validation.label,
            validation.confidence,
            top_predictions,
            confidence_status,
            include_explanation,
            detected_crop,
            crop_confidence,
            validation.metrics or {},
        )
        payload["model_backend"] = self._model_backend
        heatmap = self._gradcam_heatmap(validation.image, top_prediction["class_name"])
        if heatmap:
            payload["gradcam_heatmap"] = heatmap
            payload["gradcamHeatmap"] = heatmap
        if not include_explanation:
            payload["warning"] = WARNING_CONFIDENCE_MESSAGE
            payload["warningMessage"] = WARNING_CONFIDENCE_MESSAGE
            payload["explanation_suppressed"] = True
        return ServiceResult("success", "Disease prediction completed.", data=payload)

    def _load_model(self) -> Any | None:
        if self._model_loaded:
            return self._model

        self._model_loaded = True
        keras_model = self._load_keras_model()
        if keras_model is not None:
            return keras_model

        return self._load_legacy_torch_model()

    def _load_keras_model(self) -> Any | None:
        model_path = self.settings.disease_keras_model_path
        class_path = self.settings.disease_class_indices_path
        preprocessing_path = self.settings.disease_preprocessing_config_path
        if not (model_path.exists() and class_path.exists() and preprocessing_path.exists()):
            self._model_error = (
                "Keras disease model artifacts are missing. Expected best_model.keras, "
                "class_indices.json, and preprocessing_config.json. Falling back to legacy model if available."
            )
            logger.warning(self._model_error)
            return None

        try:
            import tensorflow as tf
        except Exception as exc:
            self._model_error = f"TensorFlow is not installed or could not be imported. {exc}"
            logger.warning(self._model_error)
            return None

        try:
            with class_path.open("r", encoding="utf-8") as class_file:
                class_indices = json.load(class_file)
            self._class_names = class_names_from_indices(class_indices)
            with preprocessing_path.open("r", encoding="utf-8") as preprocessing_file:
                self._preprocessing_config = json.load(preprocessing_file)
            self._model = tf.keras.models.load_model(model_path)
        except Exception as exc:
            self._model_error = f"Could not load Keras disease model. {exc}"
            logger.exception("Could not load Keras disease model.")
            self._model = None
            return None

        self._tensorflow = tf
        self._model_backend = "keras"
        self._model_error = ""
        return self._model

    def _load_legacy_torch_model(self) -> Any | None:
        if not self.settings.disease_model_path.exists():
            self._model_error = f"Missing disease model: {self.settings.disease_model_path}"
            logger.warning(self._model_error)
            return None

        try:
            import torch
            from utils.model import ResNet9
        except Exception as exc:
            self._model_error = f"Torch is not installed or could not be imported. {exc}"
            logger.warning(self._model_error)
            return None

        try:
            model = ResNet9(3, len(DISEASE_CLASSES))
            try:
                state_dict = torch.load(
                    self.settings.disease_model_path,
                    map_location=torch.device("cpu"),
                    weights_only=True,
                )
            except TypeError:
                state_dict = torch.load(
                    self.settings.disease_model_path,
                    map_location=torch.device("cpu"),
                )
            model.load_state_dict(state_dict)
            model.eval()
        except Exception as exc:
            self._model_error = f"Could not load disease model. {exc}"
            logger.exception("Could not load legacy disease model.")
            return None

        self._torch = torch
        self._model = model
        self._model_backend = "torch_legacy"
        self._class_names = DISEASE_CLASSES
        return self._model

    def _predict_probabilities(self, image: Image.Image) -> np.ndarray | None:
        if self._model_backend == "keras":
            return self._predict_probabilities_keras(image)
        if self._model_backend == "torch_legacy":
            return self._predict_probabilities_torch(image)
        return None

    def _predict_probabilities_keras(self, image: Image.Image) -> np.ndarray | None:
        if self._model is None:
            return None

        array = self._prepare_keras_input(image)
        probabilities = np.asarray(self._model.predict(np.expand_dims(array, 0), verbose=0))[0]
        return normalize_probabilities(probabilities)

    def _prepare_keras_input(self, image: Image.Image) -> np.ndarray:
        image_size = self._preprocessing_config.get("image_size", [300, 300])
        width, height = int(image_size[0]), int(image_size[1])
        resized = image.convert("RGB").resize((width, height))
        array = np.asarray(resized).astype(np.float32)

        if self._preprocessing_config.get("input_pixel_range") == "0_1":
            array = array / 255.0
        elif not self._preprocessing_config.get("preprocessing_inside_model", False):
            array = self._apply_keras_preprocessing(array)

        return array

    def _gradcam_heatmap(self, image: Image.Image, class_name: str) -> str:
        if self._model_backend != "keras" or self._tensorflow is None or self._model is None:
            return ""
        try:
            class_index = self._class_names.index(class_name)
            model_input = self._prepare_keras_input(image)
            return generate_gradcam_data_url(self._tensorflow, self._model, image, model_input, class_index)
        except Exception:
            logger.exception("Grad-CAM generation failed.")
            return ""

    def _apply_keras_preprocessing(self, array: np.ndarray) -> np.ndarray:
        if self._tensorflow is None:
            return array
        preprocessing_name = self._preprocessing_config.get("preprocessing_function")
        if not preprocessing_name:
            return array
        try:
            module = getattr(self._tensorflow.keras.applications, str(preprocessing_name))
            return np.asarray(module.preprocess_input(array.copy()), dtype=np.float32)
        except Exception:
            return array

    def _predict_probabilities_torch(self, image: Image.Image) -> np.ndarray | None:
        if self._model is None or self._torch is None:
            return None

        resized = image.convert("RGB").resize((256, 256))
        array = np.asarray(resized).astype(np.float32) / 255.0
        tensor = self._torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0)

        with self._torch.no_grad():
            logits = self._model(tensor)
            probabilities = self._torch.nn.functional.softmax(logits, dim=1)[0].cpu().numpy()

        return normalize_probabilities(probabilities)

    def _common_prediction_payload(
        self,
        validation: ImageValidationResult,
        top_prediction: dict[str, Any],
        top_predictions: list[dict[str, Any]],
        crop_candidates: list[dict[str, Any]],
        detected_crop: str,
        crop_confidence: float,
        confidence_status: str,
    ) -> dict[str, Any]:
        return {
            "prediction": None,
            "finalPrediction": None,
            "top_prediction": top_prediction,
            "top_predictions": top_predictions,
            "top3Predictions": top_predictions,
            "crop_detected": detected_crop,
            "cropDetected": detected_crop,
            "crop_confidence": crop_confidence,
            "cropConfidence": crop_confidence,
            "problem_type": top_prediction["problem_type"],
            "problemType": top_prediction["problem_type"],
            "diagnosis": top_prediction["diagnosis"],
            "disease_name": top_prediction["diagnosis"],
            "confidence": top_prediction["confidence"],
            "diseaseConfidence": top_prediction["confidence"],
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "image_label": validation.label,
            "image_confidence": round(validation.confidence * 100, 2),
            "imageValidationScore": round(validation.confidence * 100, 2),
            "image_quality": validation.metrics or {},
            "model_backend": self._model_backend,
            "crop_candidates": crop_candidates,
        }

    def _build_prediction_payload(
        self,
        disease_class: str,
        confidence: float,
        image_label: str,
        image_confidence: float,
        top_predictions: list[dict[str, Any]],
        confidence_status: str,
        include_explanation: bool,
        detected_crop: str,
        crop_confidence: float,
        image_quality: dict[str, float],
    ) -> dict[str, Any]:
        class_info = parse_problem_class(disease_class)
        reason, recommendations = problem_details(disease_class) if include_explanation else ("", [])
        guidance = structured_problem_guidance(class_info.problem_type, class_info.diagnosis, reason, recommendations)

        return {
            "prediction": disease_class,
            "finalPrediction": disease_class,
            "crop_detected": detected_crop,
            "cropDetected": detected_crop,
            "crop_confidence": crop_confidence,
            "cropConfidence": crop_confidence,
            "problem_type": class_info.problem_type,
            "problemType": class_info.problem_type,
            "diagnosis": class_info.diagnosis,
            "disease_name": class_info.diagnosis,
            "confidence": round(confidence * 100, 2),
            "diseaseConfidence": round(confidence * 100, 2),
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "top_prediction": top_predictions[0],
            "top_predictions": top_predictions,
            "top3Predictions": top_predictions,
            "image_label": image_label,
            "image_confidence": round(image_confidence * 100, 2),
            "imageValidationScore": round(image_confidence * 100, 2),
            "image_quality": image_quality,
            "severity": severity_for_confidence(confidence, class_info.problem_type),
            "symptoms_visible": guidance["symptoms_visible"],
            "symptoms": guidance["symptoms_visible"],
            "causes": guidance["causes"],
            "reason": reason,
            "organic_treatment": guidance["organic_treatment"],
            "chemical_treatment": guidance["chemical_treatment"],
            "prevention_tips": guidance["prevention_tips"],
            "recommended_fertilizers": guidance["recommended_fertilizers"],
            "recommended_pesticides": guidance["recommended_pesticides"],
            "treatment": recommendations or guidance["organic_treatment"] + guidance["chemical_treatment"],
            "prevention": guidance["prevention_tips"],
        }


def class_names_from_indices(class_indices: dict[str, int]) -> list[str]:
    index_to_name = {int(index): name for name, index in class_indices.items()}
    return [index_to_name[index] for index in sorted(index_to_name)]


def normalize_probabilities(probabilities: np.ndarray) -> np.ndarray:
    values = np.asarray(probabilities, dtype=np.float64)
    values = np.clip(values, 0.0, None)
    total = float(np.sum(values))
    if total <= 0:
        return np.full_like(values, 1.0 / max(1, values.size), dtype=np.float64)
    return values / total


def calibrate_probabilities(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    """Apply temperature scaling to reduce overconfident softmax outputs.

    A temperature above 1.0 softens the distribution. This does not replace
    validation-set calibration, but it gives a configurable production safety
    valve until a trained calibration temperature is exported with the model.
    """

    values = normalize_probabilities(probabilities)
    safe_temperature = max(0.05, float(temperature))
    if abs(safe_temperature - 1.0) < 1e-6:
        return values
    logits = np.log(np.clip(values, 1e-8, 1.0))
    scaled = logits / safe_temperature
    scaled -= np.max(scaled)
    exp_values = np.exp(scaled)
    return exp_values / float(np.sum(exp_values))


def crop_confidences_from_probabilities(
    probabilities: np.ndarray,
    class_names: list[str],
) -> list[dict[str, Any]]:
    crop_scores: dict[str, float] = {}
    crop_display: dict[str, str] = {}
    for class_name, probability in zip(class_names, probabilities):
        class_info = parse_problem_class(class_name)
        if not class_info.is_crop_specific:
            continue
        crop_key = normalize_crop_name(class_info.crop_detected)
        crop_scores[crop_key] = crop_scores.get(crop_key, 0.0) + float(probability)
        crop_display[crop_key] = class_info.crop_detected

    return [
        {
            "crop_detected": crop_display[crop_key],
            "cropDetected": crop_display[crop_key],
            "confidence": round(score * 100, 2),
        }
        for crop_key, score in sorted(crop_scores.items(), key=lambda item: item[1], reverse=True)
    ]


def top_predictions_from_probabilities(
    probabilities: np.ndarray,
    class_names: list[str],
    top_k: int,
    crop_filter: str | None = None,
) -> list[dict[str, Any]]:
    crop_filter_key = normalize_crop_name(crop_filter) if crop_filter else None
    candidate_indices = []
    for index, class_name in enumerate(class_names):
        class_info = parse_problem_class(class_name)
        if crop_filter_key is None or normalize_crop_name(class_info.crop_detected) == crop_filter_key:
            candidate_indices.append(index)

    ranked_indices = sorted(candidate_indices, key=lambda index: float(probabilities[index]), reverse=True)
    top_indices = ranked_indices[:top_k]
    predictions: list[dict[str, Any]] = []
    for index in top_indices:
        class_name = class_names[int(index)]
        class_info = parse_problem_class(class_name)
        predictions.append(
            {
                "class_name": class_name,
                "crop_detected": class_info.crop_detected,
                "cropDetected": class_info.crop_detected,
                "problem_type": class_info.problem_type,
                "problemType": class_info.problem_type,
                "diagnosis": class_info.diagnosis,
                "disease_name": class_info.diagnosis,
                "diseaseName": class_info.diagnosis,
                "confidence": round(float(probabilities[int(index)]) * 100, 2),
            }
        )
    return predictions


def confidence_status_for_score(confidence: float, settings: Settings) -> str:
    if confidence >= settings.disease_confidence_threshold:
        return "high_confidence"
    if confidence >= settings.disease_warning_confidence_threshold:
        return "warning_confidence"
    if confidence >= settings.disease_top3_confidence_threshold:
        return "top3_only"
    return "uncertain"


def crop_and_disease_name(disease_class: str) -> tuple[str, str]:
    class_info = parse_problem_class(disease_class)
    return class_info.crop_detected, class_info.diagnosis


def normalize_crop_name(crop_name: str | None) -> str:
    return normalize_problem_crop_name(crop_name)


def display_crop_name(crop_name: str) -> str:
    return taxonomy_display_crop_name(crop_name)


def problem_details(problem_class: str) -> tuple[str, list[str]]:
    class_info = parse_problem_class(problem_class)
    if class_info.problem_type == "Pest":
        return pest_details(class_info.diagnosis)
    if class_info.problem_type == "Healthy":
        return (
            "The leaf appears healthy based on the model output.",
            [
                "Continue regular scouting for pests and disease symptoms.",
                "Maintain balanced irrigation and crop nutrition.",
                "Recheck if new spots, curling, webbing, or insects appear.",
            ],
        )
    if class_info.problem_type == "Unknown":
        return (
            "The model classified this image as unsupported, non-leaf, blurry, or unclear.",
            [
                "Upload a close-up image of one supported crop leaf.",
                "Use natural daylight and keep the leaf in focus.",
                "Consult an agriculture expert if the issue is urgent.",
            ],
        )

    return disease_details(problem_class)


def severity_for_confidence(confidence: float, problem_type: str) -> str:
    if problem_type == "Healthy":
        return "None"
    if confidence >= 0.92:
        return "High"
    if confidence >= 0.84:
        return "Medium"
    return "Low"


def structured_problem_guidance(
    problem_type: str,
    diagnosis: str,
    reason: str,
    recommendations: list[str],
) -> dict[str, list[str]]:
    if problem_type == "Healthy":
        return {
            "symptoms_visible": ["No major disease symptoms were identified with high confidence."],
            "causes": ["The leaf pattern is closest to a healthy class."],
            "organic_treatment": ["No treatment is required. Continue routine crop scouting."],
            "chemical_treatment": ["No chemical treatment is recommended for a healthy prediction."],
            "prevention_tips": [
                "Maintain balanced irrigation and nutrition.",
                "Inspect leaves regularly for early pest or disease symptoms.",
            ],
            "recommended_fertilizers": ["Use crop-stage maintenance fertilizer only if soil testing indicates a need."],
            "recommended_pesticides": ["No pesticide is recommended unless pests are observed."],
        }

    if problem_type == "Pest":
        return {
            "symptoms_visible": [
                f"Visible pest pattern consistent with {diagnosis}.",
                "Look for insects, eggs, webbing, sticky honeydew, or leaf stippling.",
            ],
            "causes": [reason or "Pest pressure can increase with dense canopy, stressed plants, and poor scouting intervals."],
            "organic_treatment": [
                "Remove heavily infested leaves where practical.",
                "Use neem oil or insecticidal soap according to label directions.",
                "Encourage beneficial insects when possible.",
            ],
            "chemical_treatment": [
                "Use a locally registered pesticide only after confirming the pest.",
                "Rotate active ingredients to reduce resistance risk.",
            ],
            "prevention_tips": [
                "Inspect the underside of leaves weekly.",
                "Avoid excessive nitrogen that promotes soft pest-prone growth.",
                "Remove weeds and alternate hosts near the crop.",
            ],
            "recommended_fertilizers": ["Apply balanced fertilizer based on soil test results; avoid excess nitrogen."],
            "recommended_pesticides": ["Neem-based spray", "Insecticidal soap", "Locally recommended selective pesticide after expert confirmation"],
        }

    if problem_type == "Unknown":
        return {
            "symptoms_visible": ["The image is unclear, unsupported, or does not show a supported crop leaf clearly."],
            "causes": ["Low image quality, unsupported crop, non-leaf image, or symptoms outside the trained classes."],
            "organic_treatment": ["Upload a clearer close-up leaf image before applying any treatment."],
            "chemical_treatment": ["Do not apply chemical treatment based on an uncertain prediction."],
            "prevention_tips": ["Use natural daylight, keep the leaf in focus, and photograph one leaf at a time."],
            "recommended_fertilizers": ["Use soil-test-based fertilizer guidance."],
            "recommended_pesticides": ["No pesticide recommendation is available for an unknown result."],
        }

    return {
        "symptoms_visible": [
            f"Leaf symptoms are consistent with {diagnosis}.",
            "Compare the highlighted leaf areas with visible spots, lesions, discoloration, or blight patterns.",
        ],
        "causes": [reason or "Disease pressure can be influenced by weather, susceptible varieties, crop residue, and plant stress."],
        "organic_treatment": [
            "Remove and destroy severely infected leaves where practical.",
            "Improve airflow around the crop canopy.",
            "Use approved biological or copper-based products only where suitable for the crop and disease.",
        ],
        "chemical_treatment": recommendations[:3] if recommendations else [
            "Use a locally registered fungicide or bactericide only after confirming the disease.",
            "Follow label rate, pre-harvest interval, and safety directions.",
        ],
        "prevention_tips": [
            "Use resistant varieties when available.",
            "Avoid overhead irrigation late in the day.",
            "Rotate crops and remove infected residue after harvest.",
            "Scout fields regularly and act early.",
        ],
        "recommended_fertilizers": [
            "Maintain balanced NPK based on soil testing.",
            "Avoid excessive nitrogen, which can worsen some foliar disease pressure.",
        ],
        "recommended_pesticides": [
            "Use only locally registered products for the confirmed crop and disease.",
            "Rotate fungicide groups to reduce resistance risk.",
        ],
    }


def pest_details(diagnosis: str) -> tuple[str, list[str]]:
    pest_name = diagnosis.lower()
    common_steps = [
        "Isolate heavily infested leaves where practical and inspect nearby plants.",
        "Use a strong water spray or gentle wiping to remove visible insects.",
        "Apply insecticidal soap or neem-based spray according to label directions.",
        "Repeat scouting after 5 to 7 days because eggs and hidden insects may remain.",
    ]
    if "mealybug" in pest_name:
        return (
            "White cotton-like insect clusters or sticky honeydew can indicate mealybug infestation.",
            [
                "Remove visible mealybugs with a cotton swab dipped in diluted alcohol where safe for the crop.",
                *common_steps,
                "Control ants because they can protect mealybugs for honeydew.",
            ],
        )
    if "aphid" in pest_name:
        return (
            "Small soft-bodied insects on tender shoots can cause curling, yellowing, and sticky honeydew.",
            [
                *common_steps,
                "Encourage natural enemies such as lady beetles and lacewings when possible.",
                "Avoid excessive nitrogen, which can encourage soft growth attractive to aphids.",
            ],
        )
    if "whitefly" in pest_name:
        return (
            "Tiny white flying insects on leaf undersides can transmit viruses and cause yellowing.",
            [
                "Use yellow sticky traps for monitoring adult whiteflies.",
                *common_steps,
                "Remove heavily infested lower leaves only when it will not stress the crop.",
            ],
        )
    if "scale" in pest_name:
        return (
            "Scale insects appear as small fixed bumps on stems or leaves and can produce honeydew.",
            [
                "Prune heavily infested twigs where suitable.",
                "Use horticultural oil or insecticidal soap according to label directions.",
                "Repeat treatment because armored scales can be difficult to control.",
                "Monitor ants and honeydew buildup.",
            ],
        )
    if "spider" in pest_name:
        return (
            "Fine webbing, stippling, and bronzing can indicate spider mite pressure.",
            [
                "Increase humidity around plants where crop conditions allow.",
                "Spray leaf undersides with water to reduce mite numbers.",
                "Use a registered miticide or insecticidal soap when infestation is severe.",
                "Avoid broad-spectrum insecticides that can remove mite predators.",
            ],
        )
    return (
        "The model detected a likely insect pest instead of a crop disease.",
        common_steps,
    )


def disease_details(disease_class: str) -> tuple[str, list[str]]:
    html = disease_dic.get(disease_class, "")
    text = clean_html_text(html)

    cause = ""
    cause_match = re.search(
        r"Cause of disease:\s*(.*?)(?:How to prevent/cure the disease|$)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if cause_match:
        cause = re.sub(r"\s+", " ", cause_match.group(1)).strip()
    elif text:
        cause = re.sub(r"\s+", " ", text).strip()

    recommendations: list[str] = []
    recommendation_match = re.search(
        r"How to prevent/cure the disease\s*(.*)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if recommendation_match:
        recommendations = split_numbered_items(recommendation_match.group(1))

    return cause, recommendations

```

## app/services/fertilizer_service.py

```python
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from config import Settings
from utils.helpers import ServiceResult, parse_int_field, sanitize_text


logger = logging.getLogger(__name__)

NUTRIENT_NAMES = {
    "N": "Nitrogen",
    "P": "Phosphorous",
    "K": "Potassium",
}

STATUS_BADGE_CLASSES = {
    "LOW": "warning",
    "BALANCED": "success",
    "HIGH": "danger",
}

REQUIRED_CROPS = {
    "apple",
    "banana",
    "blackgram",
    "chickpea",
    "coconut",
    "coffee",
    "cotton",
    "grapes",
    "jute",
    "kidneybeans",
    "lentil",
    "maize",
    "mango",
    "mothbeans",
    "mungbean",
    "muskmelon",
    "orange",
    "papaya",
    "pigeonpeas",
    "pomegranate",
    "rice",
    "watermelon",
}


@dataclass(frozen=True)
class FertilizerInput:
    crop_name: str
    nitrogen: int
    phosphorous: int
    potassium: int


def get_nutrient_status(
    current_value: int,
    target_value: int,
    tolerance: int,
) -> dict[str, int | str]:
    """Classify a nutrient using a configurable tolerance band.

    This fixes the original bug where every value above the target was marked
    HIGH and every value below the target was marked LOW. With the default
    tolerance of 10, Rice N=90 and target N=80 is now BALANCED.
    """

    safe_tolerance = max(0, int(tolerance))
    lower_limit = target_value - safe_tolerance
    upper_limit = target_value + safe_tolerance
    signed_difference = current_value - target_value
    absolute_difference = abs(signed_difference)

    if current_value < lower_limit:
        status = "LOW"
    elif current_value > upper_limit:
        status = "HIGH"
    else:
        status = "BALANCED"

    return {
        "status": status,
        "difference": absolute_difference,
        "signed_difference": signed_difference,
        "lower_limit": lower_limit,
        "upper_limit": upper_limit,
        "recommendationType": status.lower(),
        "recommendation_type": status.lower(),
    }


def get_severity(status: str, difference: int) -> str:
    """Return severity for nutrient correction.

    Balanced nutrients are shown as None because no correction is needed. Low
    and High nutrients follow the requested Mild/Moderate/Severe thresholds.
    """

    if status == "BALANCED":
        return "None"
    if difference <= 10:
        return "Mild"
    if difference <= 30:
        return "Moderate"
    return "Severe"


class FertilizerService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._crop_targets: dict[str, dict[str, int]] | None = None
        self._recommendations: dict[str, Any] | None = None
        self._target_load_error = ""
        self._recommendation_load_error = ""

    @property
    def available_crops(self) -> list[str]:
        targets = self._load_targets()
        return sorted(targets.keys())

    @property
    def data_status(self) -> dict[str, str | bool]:
        targets = self._load_targets()
        recommendations = self._load_recommendations()
        errors = [
            error
            for error in [self._target_load_error, self._recommendation_load_error]
            if error
        ]
        return {
            "available": bool(targets) and bool(recommendations),
            "path": str(self.settings.fertilizer_targets_path),
            "error": " ".join(errors),
        }

    def parse_form(self, form: dict[str, Any]) -> FertilizerInput | ServiceResult:
        errors: list[str] = []
        crop_name = sanitize_text(form.get("cropname"), 80).lower()
        nitrogen = parse_int_field(form, "nitrogen", "Nitrogen", 0, 1000, errors)
        phosphorous = parse_int_field(form, "phosphorous", "Phosphorous", 0, 1000, errors)
        potassium = parse_int_field(form, "pottasium", "Potassium", 0, 1000, errors)

        if not crop_name:
            errors.append("Crop selection is required.")
        elif crop_name not in self.available_crops:
            errors.append("Please choose a supported crop.")

        if errors:
            return ServiceResult(
                "validation_error",
                "Please correct the fertilizer recommendation form.",
                errors=errors,
            )

        return FertilizerInput(
            crop_name=crop_name,
            nitrogen=nitrogen or 0,
            phosphorous=phosphorous or 0,
            potassium=potassium or 0,
        )

    def recommend(self, fertilizer_input: FertilizerInput) -> ServiceResult:
        targets = self._load_targets()
        recommendations_config = self._load_recommendations()
        if not targets or not recommendations_config:
            errors = [
                error
                for error in [self._target_load_error, self._recommendation_load_error]
                if error
            ]
            if errors:
                logger.error("Fertilizer reference data unavailable: %s", " ".join(errors))
            return ServiceResult(
                "data_unavailable",
                "Fertilizer guidance is temporarily unavailable. Please try again later.",
                errors=errors,
            )

        crop_target = targets.get(fertilizer_input.crop_name)
        if crop_target is None:
            return ServiceResult(
                "validation_error",
                "Please choose a supported crop.",
            )

        nutrient_inputs = {
            "N": fertilizer_input.nitrogen,
            "P": fertilizer_input.phosphorous,
            "K": fertilizer_input.potassium,
        }
        tolerance = self.settings.fertilizer_tolerance_units
        analysis = [
            self._build_nutrient_analysis(
                nutrient_key,
                current_value,
                crop_target[nutrient_key],
                tolerance,
            )
            for nutrient_key, current_value in nutrient_inputs.items()
        ]

        recommendation_sections = [
            self._recommendation_section(recommendations_config, nutrient)
            for nutrient in analysis
        ]
        overall_status = (
            "balanced"
            if all(nutrient["status"] == "BALANCED" for nutrient in analysis)
            else "needs_adjustment"
        )
        crop_title = self._display_crop_name(fertilizer_input.crop_name)

        return ServiceResult(
            "success",
            "Fertilizer recommendation completed.",
            data={
                "crop_name": crop_title,
                "overall_status": overall_status,
                "overall_message": self._overall_message(crop_title, analysis),
                "tolerance": tolerance,
                "analysis": analysis,
                "recommendation_sections": recommendation_sections,
                "recommendations": [
                    item
                    for section in recommendation_sections
                    for item in section["items"]
                ],
                "target": crop_target,
            },
        )

    def _build_nutrient_analysis(
        self,
        nutrient_key: str,
        current_value: int,
        target_value: int,
        tolerance: int,
    ) -> dict[str, int | str]:
        status_data = get_nutrient_status(current_value, target_value, tolerance)
        status = str(status_data["status"])
        difference = int(status_data["difference"])
        return {
            "key": nutrient_key,
            "name": NUTRIENT_NAMES[nutrient_key],
            "current": current_value,
            "target": target_value,
            "status": status,
            "status_label": status.title(),
            "severity": get_severity(status, difference),
            "badge_class": STATUS_BADGE_CLASSES[status],
            **status_data,
        }

    def _recommendation_section(
        self,
        recommendations_config: dict[str, Any],
        nutrient: dict[str, int | str],
    ) -> dict[str, Any]:
        nutrient_key = str(nutrient["key"])
        status = str(nutrient["status"])
        section_config = recommendations_config[nutrient_key][status]
        return {
            "nutrient": nutrient_key,
            "status": status,
            "title": section_config["label"],
            "summary": section_config["summary"],
            "items": section_config["recommendations"],
            "badge_class": STATUS_BADGE_CLASSES[status],
        }

    def _overall_message(
        self,
        crop_title: str,
        analysis: list[dict[str, int | str]],
    ) -> str:
        low = [str(item["name"]) for item in analysis if item["status"] == "LOW"]
        high = [str(item["name"]) for item in analysis if item["status"] == "HIGH"]
        balanced = [
            str(item["name"]) for item in analysis if item["status"] == "BALANCED"
        ]

        if not low and not high:
            return f"The soil nutrients are within the recommended range for {crop_title}."

        sentences: list[str] = []
        if low:
            sentences.append(f"{self._join_words(low)} {'is' if len(low) == 1 else 'are'} deficient.")
        if high:
            sentences.append(
                f"{self._join_words(high)} {'is' if len(high) == 1 else 'are'} above the recommended range."
            )
        if balanced:
            sentences.append(
                f"{self._join_words(balanced)} {'is' if len(balanced) == 1 else 'are'} within the recommended range."
            )
        return " ".join(sentences)

    def _load_targets(self) -> dict[str, dict[str, int]]:
        if self._crop_targets is not None:
            return self._crop_targets

        self._crop_targets = {}
        path = self.settings.fertilizer_targets_path
        if not path.exists():
            self._target_load_error = f"Missing crop NPK target data: {path}"
            return self._crop_targets

        try:
            with path.open("r", encoding="utf-8") as target_file:
                raw_targets = json.load(target_file)
            self._crop_targets = self._normalize_targets(raw_targets)
            missing_crops = sorted(REQUIRED_CROPS - set(self._crop_targets))
            if missing_crops:
                raise ValueError(
                    "Crop NPK target data is missing crops: " + ", ".join(missing_crops)
                )
        except Exception as exc:
            self._target_load_error = f"Could not load crop NPK targets. {exc}"
            self._crop_targets = {}

        return self._crop_targets

    def _normalize_targets(self, raw_targets: dict[str, Any]) -> dict[str, dict[str, int]]:
        targets: dict[str, dict[str, int]] = {}
        for crop_name, values in raw_targets.items():
            crop_key = sanitize_text(str(crop_name), 80).lower()
            if not crop_key:
                continue
            targets[crop_key] = {
                nutrient: self._target_value(values, crop_name, nutrient)
                for nutrient in NUTRIENT_NAMES
            }
        return targets

    def _target_value(self, values: dict[str, Any], crop_name: str, nutrient: str) -> int:
        try:
            value = int(float(values[nutrient]))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{crop_name} is missing a valid {nutrient} target.") from exc

        if value < 0 or value > 1000:
            raise ValueError(f"{crop_name} {nutrient} target must be between 0 and 1000.")
        return value

    def _load_recommendations(self) -> dict[str, Any]:
        if self._recommendations is not None:
            return self._recommendations

        self._recommendations = {}
        path = self.settings.fertilizer_recommendations_path
        if not path.exists():
            self._recommendation_load_error = f"Missing fertilizer recommendations: {path}"
            return self._recommendations

        try:
            with path.open("r", encoding="utf-8") as recommendations_file:
                data = json.load(recommendations_file)
            self._validate_recommendation_config(data)
            self._recommendations = data
        except Exception as exc:
            self._recommendation_load_error = (
                f"Could not load fertilizer recommendations. {exc}"
            )
            self._recommendations = {}

        return self._recommendations

    def _validate_recommendation_config(self, data: dict[str, Any]) -> None:
        required_fields = ["label", "summary", "recommendations"]
        for nutrient_key in NUTRIENT_NAMES:
            nutrient_config = data.get(nutrient_key)
            if not isinstance(nutrient_config, dict):
                raise ValueError(f"{nutrient_key} recommendation section is missing.")
            for status in ["LOW", "BALANCED", "HIGH"]:
                status_config = nutrient_config.get(status)
                if not isinstance(status_config, dict):
                    raise ValueError(f"{nutrient_key}.{status} recommendations are missing.")
                for field in required_fields:
                    if field not in status_config:
                        raise ValueError(
                            f"{nutrient_key}.{status} recommendation is missing {field}."
                        )

    def _display_crop_name(self, crop_key: str) -> str:
        display_names = {
            "blackgram": "Blackgram",
            "kidneybeans": "Kidneybeans",
            "mothbeans": "Mothbeans",
            "mungbean": "Mungbean",
            "pigeonpeas": "Pigeonpeas",
        }
        return display_names.get(crop_key, crop_key.title())

    def _join_words(self, words: list[str]) -> str:
        if len(words) <= 1:
            return "".join(words)
        if len(words) == 2:
            return f"{words[0]} and {words[1]}"
        return f"{', '.join(words[:-1])}, and {words[-1]}"

```

## app/utils/gradcam.py

```python
from __future__ import annotations

import base64
from io import BytesIO
from typing import Any

import numpy as np
from PIL import Image


def generate_gradcam_data_url(
    tf: Any,
    model: Any,
    image: Image.Image,
    model_input: np.ndarray,
    class_index: int,
    alpha: float = 0.42,
) -> str:
    conv_layer = find_last_conv_layer(model)
    if conv_layer is None:
        return ""

    grad_model = tf.keras.Model(model.inputs, [conv_layer.output, model.output])
    input_tensor = tf.convert_to_tensor(np.expand_dims(model_input, 0), dtype=tf.float32)
    with tf.GradientTape() as tape:
        conv_outputs, predictions = grad_model(input_tensor, training=False)
        loss = predictions[:, class_index]
    gradients = tape.gradient(loss, conv_outputs)
    if gradients is None:
        return ""

    pooled_gradients = tf.reduce_mean(gradients, axis=(0, 1, 2))
    heatmap = tf.reduce_sum(tf.multiply(pooled_gradients, conv_outputs[0]), axis=-1)
    heatmap = tf.maximum(heatmap, 0)
    max_value = tf.reduce_max(heatmap)
    if float(max_value.numpy()) <= 0:
        return ""
    heatmap = (heatmap / max_value).numpy()
    return overlay_heatmap(image, heatmap, alpha)


def find_last_conv_layer(model: Any) -> Any | None:
    for layer in reversed(model.layers):
        class_name = layer.__class__.__name__.lower()
        if "conv" in class_name and len(getattr(layer, "output_shape", [])) != 0:
            return layer
        if hasattr(layer, "layers"):
            nested = find_last_conv_layer(layer)
            if nested is not None:
                return nested
    return None


def overlay_heatmap(image: Image.Image, heatmap: np.ndarray, alpha: float) -> str:
    base = image.convert("RGB").resize((224, 224))
    heatmap_image = Image.fromarray(np.uint8(255 * heatmap)).resize(base.size)
    heatmap_array = np.asarray(heatmap_image, dtype=np.float32) / 255.0
    color = np.zeros((base.height, base.width, 3), dtype=np.float32)
    color[..., 0] = np.clip(1.7 * heatmap_array, 0, 1)
    color[..., 1] = np.clip(1.7 * (1.0 - np.abs(heatmap_array - 0.55) * 2.0), 0, 1)
    color[..., 2] = np.clip(1.2 * (1.0 - heatmap_array), 0, 1)
    base_array = np.asarray(base, dtype=np.float32) / 255.0
    blended = np.clip((1.0 - alpha) * base_array + alpha * color, 0, 1)
    output = Image.fromarray(np.uint8(blended * 255))
    buffer = BytesIO()
    output.save(buffer, format="JPEG", quality=90)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"

```

## app/training/dataset_merge.py

```python
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import IMAGE_EXTENSIONS, sha256_file, write_csv, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, canonical_class_name, supported_class_report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge multiple public plant disease datasets into one class layout.")
    parser.add_argument(
        "--source",
        action="append",
        required=True,
        help="Dataset source in the form Name=C:\\path\\to\\dataset. Repeat for PlantVillage, PlantDoc, FieldPlant, etc.",
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--class-map", type=Path, help="Optional JSON mapping raw class names to Harvestify class names.")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    class_map = read_class_map(args.class_map)
    sources = parse_sources(args.source)
    if not args.dry_run:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    merged_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    seen_output_names: set[str] = set()

    for source_name, source_dir in sources:
        if not source_dir.exists():
            skipped_rows.append({"source": source_name, "path": str(source_dir), "reason": "source_missing"})
            continue

        for image_path in iter_source_images(source_dir):
            raw_class = image_path.parent.name
            canonical = canonical_class_name(class_map.get(raw_class, raw_class))
            if canonical not in SUPPORTED_PROBLEM_CLASSES:
                skipped_rows.append(
                    {
                        "source": source_name,
                        "path": str(image_path),
                        "raw_class": raw_class,
                        "canonical_class": canonical,
                        "reason": "unsupported_or_unmapped_class",
                    }
                )
                continue

            digest = sha256_file(image_path)
            output_name = unique_name(source_name, image_path, digest, seen_output_names)
            destination = args.output_dir / canonical / output_name
            counts[canonical] += 1
            merged_rows.append(
                {
                    "source": source_name,
                    "source_path": str(image_path),
                    "raw_class": raw_class,
                    "canonical_class": canonical,
                    "destination_path": str(destination),
                    "sha256": digest,
                }
            )
            if not args.dry_run:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(image_path, destination)

    summary = {
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "sources": [{"name": name, "path": str(path)} for name, path in sources],
        "merged_images": len(merged_rows),
        "skipped_images": len(skipped_rows),
        "class_counts": dict(sorted(counts.items())),
        "class_schema": supported_class_report(list(counts.keys())),
        "next_step": "Run dataset_cleaning.py on this merged dataset.",
    }
    write_json(args.output_dir / "merge_summary.json", summary)
    write_csv(args.output_dir / "merged_images.csv", merged_rows)
    write_csv(args.output_dir / "skipped_images.csv", skipped_rows)
    print(f"Merged images: {len(merged_rows)}")
    print(f"Skipped images: {len(skipped_rows)}")
    for class_name, count in sorted(counts.items()):
        print(f"{class_name}: {count}")


def parse_sources(raw_sources: list[str]) -> list[tuple[str, Path]]:
    parsed: list[tuple[str, Path]] = []
    for raw_source in raw_sources:
        if "=" not in raw_source:
            raise ValueError(f"Source must use Name=Path format: {raw_source}")
        name, path = raw_source.split("=", 1)
        parsed.append((name.strip(), Path(path.strip())))
    return parsed


def read_class_map(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    with path.open("r", encoding="utf-8") as map_file:
        data = json.load(map_file)
    if not isinstance(data, dict):
        raise ValueError("Class map must be a JSON object.")
    return {str(key): str(value) for key, value in data.items()}


def iter_source_images(source_dir: Path):
    for path in sorted(source_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def unique_name(source_name: str, image_path: Path, digest: str, used_names: set[str]) -> str:
    safe_source = "".join(char if char.isalnum() else "_" for char in source_name)[:30]
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in image_path.stem)[:80]
    name = f"{safe_source}_{safe_stem}_{digest[:12]}{image_path.suffix.lower()}"
    counter = 1
    while name in used_names:
        name = f"{safe_source}_{safe_stem}_{digest[:12]}_{counter}{image_path.suffix.lower()}"
        counter += 1
    used_names.add(name)
    return name


if __name__ == "__main__":
    main()

```

## app/training/dataset_cleaning.py

```python
from __future__ import annotations

import argparse
import csv
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import (
    average_hash,
    hamming_distance_hex,
    laplacian_variance,
    perceptual_hash,
    safe_open_rgb,
    sha256_file,
    write_json,
)
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, canonical_class_name, supported_class_report


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean and normalize a Harvestify crop problem image dataset.")
    parser.add_argument("--source-dir", required=True, type=Path, help="Raw class-folder dataset.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Clean copied dataset output.")
    parser.add_argument("--reports-dir", default=Path("artifacts/problem_dataset_cleaning"), type=Path)
    parser.add_argument("--blur-threshold", default=45.0, type=float)
    parser.add_argument("--min-images-warning", default=300, type=int)
    parser.add_argument("--target-size", default=224, type=int)
    parser.add_argument("--max-images-per-class", default=0, type=int, help="0 keeps every accepted image.")
    parser.add_argument("--phash-distance-threshold", default=4, type=int)
    parser.add_argument("--route-blurry-to-unknown", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.source_dir.exists():
        raise FileNotFoundError(f"Dataset folder not found: {args.source_dir}")

    args.reports_dir.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    seen_hashes: dict[str, Path] = {}
    seen_phashes: list[tuple[str, Path]] = []
    copied_counts: Counter[str] = Counter()
    rejected_rows: list[dict[str, Any]] = []
    accepted_rows: list[dict[str, Any]] = []
    near_hashes: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for image_path in iter_images(args.source_dir):
        raw_class = image_path.parent.name
        canonical_class = canonical_class_name(raw_class)
        if canonical_class not in SUPPORTED_PROBLEM_CLASSES:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "unsupported_class_name"))
            continue

        image = safe_open_rgb(image_path)
        if image is None:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "corrupted_or_unreadable"))
            continue

        file_hash = sha256_file(image_path)
        if file_hash in seen_hashes:
            rejected_rows.append(
                row(image_path, raw_class, canonical_class, "exact_duplicate", duplicate_of=str(seen_hashes[file_hash]))
            )
            continue
        seen_hashes[file_hash] = image_path

        phash = perceptual_hash(image)
        near_duplicate = next(
            (
                existing
                for existing_hash, existing in seen_phashes
                if hamming_distance_hex(phash, existing_hash) <= args.phash_distance_threshold
            ),
            None,
        )
        if near_duplicate is not None:
            rejected_rows.append(
                row(image_path, raw_class, canonical_class, "perceptual_duplicate", duplicate_of=str(near_duplicate))
            )
            continue
        seen_phashes.append((phash, image_path))

        blur_score = laplacian_variance(image)
        target_class = canonical_class
        if blur_score < args.blur_threshold and canonical_class != "Unknown___Blurry_image":
            if args.route_blurry_to_unknown:
                target_class = "Unknown___Blurry_image"
            else:
                rejected_rows.append(row(image_path, raw_class, canonical_class, "too_blurry", blur_score=blur_score))
                continue

        if args.max_images_per_class > 0 and copied_counts[target_class] >= args.max_images_per_class:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "class_balance_limit_reached"))
            continue

        destination = args.output_dir / target_class / normalized_filename(image_path, file_hash)
        copied_counts[target_class] += 1
        accepted_rows.append(
            {
                "source_path": str(image_path),
                "target_class": target_class,
                "sha256": file_hash,
                "average_hash": average_hash(image),
                "perceptual_hash": phash,
                "width": image.width,
                "height": image.height,
                "blur_score": round(blur_score, 4),
            }
        )
        near_hashes[target_class].append({"path": str(image_path), "average_hash": accepted_rows[-1]["average_hash"]})

        if not args.dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            resized = image.resize((args.target_size, args.target_size))
            resized.save(destination, quality=95)

    low_count_classes = [
        {"class_name": class_name, "count": copied_counts.get(class_name, 0)}
        for class_name in SUPPORTED_PROBLEM_CLASSES
        if copied_counts.get(class_name, 0) < args.min_images_warning
    ]
    summary = {
        "source_dir": str(args.source_dir),
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "accepted_images": len(accepted_rows),
        "rejected_images": len(rejected_rows),
        "target_size": [args.target_size, args.target_size],
        "phash_distance_threshold": args.phash_distance_threshold,
        "max_images_per_class": args.max_images_per_class,
        "class_counts": dict(sorted(copied_counts.items())),
        "low_count_classes": low_count_classes,
        "class_schema": supported_class_report(list(copied_counts.keys())),
        "notes": [
            "Wrong labels and subtle symptom confusion require human review; see accepted_images.csv.",
            "Add real field images for pest and unknown classes before final training.",
            "Classes below 300 images are flagged because they are likely to underperform.",
        ],
    }
    write_json(args.reports_dir / "cleaning_summary.json", summary)
    write_csv(args.reports_dir / "accepted_images.csv", accepted_rows)
    write_csv(args.reports_dir / "rejected_images.csv", rejected_rows)
    write_csv(args.reports_dir / "low_count_classes.csv", low_count_classes)
    print_counts(summary)


def iter_images(dataset_dir: Path):
    for path in sorted(dataset_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def normalized_filename(path: Path, file_hash: str) -> str:
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in path.stem)[:80]
    return f"{safe_stem}_{file_hash[:12]}{path.suffix.lower()}"


def row(path: Path, raw_class: str, canonical_class: str, reason: str, **extra: Any) -> dict[str, Any]:
    return {
        "path": str(path),
        "raw_class": raw_class,
        "canonical_class": canonical_class,
        "reason": reason,
        **extra,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: list[str] = []
    for item in rows:
        for key in item:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_counts(summary: dict[str, Any]) -> None:
    print("Accepted images:", summary["accepted_images"])
    print("Rejected images:", summary["rejected_images"])
    print("Image count per class:")
    for class_name, count in summary["class_counts"].items():
        print(f"  {class_name}: {count}")
    if summary["low_count_classes"]:
        print("\nClasses with fewer than the required image count:")
        for item in summary["low_count_classes"]:
            print(f"  {item['class_name']}: {item['count']}")


if __name__ == "__main__":
    main()

```

## app/training/dataset_split.py

```python
from __future__ import annotations

import argparse
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import safe_open_rgb, sha256_file, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, supported_class_report


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a stratified 70/15/15 Harvestify problem dataset split.")
    parser.add_argument("--dataset-dir", required=True, type=Path, help="Clean class-folder dataset.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output folder with train/val/test.")
    parser.add_argument("--train-ratio", default=0.70, type=float)
    parser.add_argument("--val-ratio", default=0.15, type=float)
    parser.add_argument("--test-ratio", default=0.15, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    validate_ratios(args.train_ratio, args.val_ratio, args.test_ratio)
    rng = random.Random(args.seed)

    split_rows: list[dict[str, Any]] = []
    split_counts: dict[str, Counter[str]] = {"train": Counter(), "validation": Counter(), "test": Counter()}
    class_names = sorted(path.name for path in args.dataset_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {args.dataset_dir}")

    for class_name in class_names:
        groups = duplicate_groups(args.dataset_dir / class_name)
        rng.shuffle(groups)
        targets = split_targets(sum(len(group) for group in groups), args.train_ratio, args.val_ratio)
        assigned = {"train": 0, "validation": 0, "test": 0}

        for group in groups:
            split_name = choose_split(assigned, targets)
            assigned[split_name] += len(group)
            split_counts[split_name][class_name] += len(group)
            for image_path in group:
                destination = args.output_dir / split_name / class_name / image_path.name
                split_rows.append(
                    {
                        "source_path": str(image_path),
                        "split": split_name,
                        "class_name": class_name,
                        "destination_path": str(destination),
                    }
                )
                if not args.dry_run:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(image_path, destination)

    class_indices = {class_name: index for index, class_name in enumerate(sorted(class_names))}
    if not args.dry_run:
        write_json(args.output_dir / "class_indices.json", class_indices)

    summary = {
        "dataset_dir": str(args.dataset_dir),
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "ratios": {"train": args.train_ratio, "validation": args.val_ratio, "test": args.test_ratio},
        "class_schema": supported_class_report(class_names),
        "class_indices": class_indices,
        "split_counts": {split: dict(counts) for split, counts in split_counts.items()},
        "total_images": len(split_rows),
    }
    write_json(args.output_dir / "split_summary.json", summary)
    print_summary(summary)


def validate_ratios(train: float, val: float, test: float) -> None:
    total = train + val + test
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Split ratios must sum to 1.0. Current sum: {total}")


def duplicate_groups(class_dir: Path) -> list[list[Path]]:
    by_hash: dict[str, list[Path]] = defaultdict(list)
    for path in sorted(class_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if safe_open_rgb(path) is None:
            continue
        by_hash[sha256_file(path)].append(path)
    return list(by_hash.values())


def split_targets(total: int, train_ratio: float, val_ratio: float) -> dict[str, int]:
    train_count = int(round(total * train_ratio))
    val_count = int(round(total * val_ratio))
    test_count = max(0, total - train_count - val_count)
    return {"train": train_count, "validation": val_count, "test": test_count}


def choose_split(assigned: dict[str, int], targets: dict[str, int]) -> str:
    deficits = {split: targets[split] - assigned[split] for split in ["train", "validation", "test"]}
    return max(deficits, key=lambda split: (deficits[split], split == "train"))


def print_summary(summary: dict[str, Any]) -> None:
    print("Total images:", summary["total_images"])
    for split_name, counts in summary["split_counts"].items():
        print(f"\n{split_name}:")
        for class_name, count in sorted(counts.items()):
            print(f"  {class_name}: {count}")


if __name__ == "__main__":
    main()

```

## app/training/train_production_model.py

```python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.utils.class_weight import compute_class_weight

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train production Harvestify disease model with EfficientNetV2-B3.")
    parser.add_argument("--split-dir", required=True, type=Path, help="Folder containing train/validation/test.")
    parser.add_argument("--output-dir", default=Path("artifacts/production_disease_model"), type=Path)
    parser.add_argument("--epochs", default=35, type=int)
    parser.add_argument("--fine-tune-epochs", default=25, type=int)
    parser.add_argument("--batch-size", default=24, type=int)
    parser.add_argument("--learning-rate", default=3e-4, type=float)
    parser.add_argument("--fine-tune-learning-rate", default=3e-5, type=float)
    parser.add_argument("--weight-decay", default=1e-4, type=float)
    parser.add_argument("--label-smoothing", default=0.05, type=float)
    parser.add_argument("--dropout", default=0.35, type=float)
    parser.add_argument("--clipnorm", default=1.0, type=float)
    parser.add_argument("--patience", default=8, type=int)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--mixed-precision", action="store_true")
    parser.add_argument("--use-clahe", action="store_true")
    parser.add_argument("--mixup-probability", default=0.35, type=float)
    parser.add_argument("--cutmix-probability", default=0.35, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    if args.mixed_precision:
        tf.keras.mixed_precision.set_global_policy("mixed_float16")

    tf.keras.utils.set_random_seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = args.output_dir / "tensorboard"
    final_dir = args.output_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)

    train_dir = args.split_dir / "train"
    validation_dir = validation_path(args.split_dir)
    test_dir = args.split_dir / "test"
    class_names = sorted(path.name for path in train_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {train_dir}")

    num_classes = len(class_names)
    train_ds, val_ds, test_ds = build_datasets(tf, train_dir, validation_dir, test_dir, class_names, args)
    class_weights = build_class_weights(train_dir, class_names)

    model = build_model(tf, num_classes, args.dropout)
    compile_model(tf, model, args.learning_rate, args.weight_decay, args.clipnorm, args.label_smoothing)
    frozen_checkpoint = args.output_dir / "efficientnetv2b3_frozen_best.keras"
    frozen_history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.epochs,
        class_weight=class_weights,
        callbacks=callbacks(tf, frozen_checkpoint, logs_dir / "frozen", args.patience),
    )

    model = tf.keras.models.load_model(frozen_checkpoint, compile=False)
    set_backbone_trainable(model, True)
    compile_model(tf, model, args.fine_tune_learning_rate, args.weight_decay, args.clipnorm, args.label_smoothing)
    fine_tuned_checkpoint = args.output_dir / "efficientnetv2b3_fine_tuned_best.keras"
    fine_history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.fine_tune_epochs,
        class_weight=class_weights,
        callbacks=callbacks(tf, fine_tuned_checkpoint, logs_dir / "fine_tune", args.patience),
    )

    best_model = tf.keras.models.load_model(fine_tuned_checkpoint, compile=False)
    final_model_path = final_dir / "best_model.keras"
    best_model.save(final_model_path)
    class_indices = {class_name: index for index, class_name in enumerate(class_names)}
    preprocessing_config = {
        "image_size": [224, 224],
        "color_mode": "rgb",
        "input_pixel_range": "0_255",
        "preprocessing_inside_model": True,
        "preprocessing_function": "efficientnet_v2",
        "model_name": "EfficientNetV2B3",
        "confidence_thresholds": {"high": 0.85, "minimum_final_prediction": 0.80, "top3": 0.60},
        "temperature": 1.0,
        "augmentation_used_for_training": [
            "random_rotation",
            "horizontal_flip",
            "vertical_flip",
            "random_zoom",
            "random_crop",
            "brightness_adjustment",
            "contrast_adjustment",
            "hue_saturation_adjustment",
            "gaussian_noise",
            "gaussian_blur",
            "motion_blur",
            "random_shadow",
            "random_perspective",
            "clahe_optional",
            "cutmix",
            "mixup",
        ],
    }
    write_json(final_dir / "class_indices.json", class_indices)
    write_json(final_dir / "preprocessing_config.json", preprocessing_config)
    write_json(final_dir / "training_history.json", {"frozen": frozen_history.history, "fine_tune": fine_history.history})

    metrics = evaluate(best_model, test_ds, class_names)
    write_json(final_dir / "test_metrics.json", metrics)
    write_csv(final_dir / "per_class_accuracy.csv", metrics["per_class_accuracy"])
    write_csv(final_dir / "confusion_matrix.csv", confusion_matrix_rows(metrics["confusion_matrix"], class_names))
    write_csv(final_dir / "classification_report.csv", classification_report_rows(metrics["classification_report"]))
    print(json.dumps({"final_model": str(final_model_path), "test_accuracy": metrics["accuracy"], "top3": metrics["top3_accuracy"]}, indent=2))


def validation_path(split_dir: Path) -> Path:
    validation_dir = split_dir / "validation"
    return validation_dir if validation_dir.exists() else split_dir / "val"


def build_datasets(tf: Any, train_dir: Path, validation_dir: Path, test_dir: Path, class_names: list[str], args: argparse.Namespace):
    common = {
        "image_size": (224, 224),
        "batch_size": args.batch_size,
        "label_mode": "int",
        "class_names": class_names,
    }
    train_raw = tf.keras.utils.image_dataset_from_directory(train_dir, shuffle=True, seed=args.seed, **common)
    val_raw = tf.keras.utils.image_dataset_from_directory(validation_dir, shuffle=False, **common)
    test_raw = tf.keras.utils.image_dataset_from_directory(test_dir, shuffle=False, **common)

    num_classes = len(class_names)
    train_ds = train_raw.map(
        lambda images, labels: prepare_training_batch(tf, images, labels, num_classes, args),
        num_parallel_calls=tf.data.AUTOTUNE,
    )
    val_ds = val_raw.map(lambda images, labels: prepare_eval_batch(tf, images, labels, num_classes), num_parallel_calls=tf.data.AUTOTUNE)
    test_ds = test_raw.map(lambda images, labels: prepare_eval_batch(tf, images, labels, num_classes), num_parallel_calls=tf.data.AUTOTUNE)
    return train_ds.prefetch(tf.data.AUTOTUNE), val_ds.prefetch(tf.data.AUTOTUNE), test_ds.prefetch(tf.data.AUTOTUNE)


def prepare_eval_batch(tf: Any, images: Any, labels: Any, num_classes: int):
    return tf.cast(images, tf.float32), tf.one_hot(labels, depth=num_classes)


def prepare_training_batch(tf: Any, images: Any, labels: Any, num_classes: int, args: argparse.Namespace):
    images = tf.cast(images, tf.float32)
    labels = tf.one_hot(labels, depth=num_classes)
    images = advanced_augment(tf, images, args)
    images, labels = maybe_mixup(tf, images, labels, args.mixup_probability)
    images, labels = maybe_cutmix(tf, images, labels, args.cutmix_probability)
    return tf.clip_by_value(images, 0.0, 255.0), labels


def advanced_augment(tf: Any, images: Any, args: argparse.Namespace):
    images = tf.image.random_flip_left_right(images)
    images = tf.image.random_flip_up_down(images)
    images = tf.keras.layers.RandomRotation(0.08)(images, training=True)
    images = tf.keras.layers.RandomZoom(0.12)(images, training=True)
    images = tf.keras.layers.RandomContrast(0.18)(images, training=True)
    if hasattr(tf.keras.layers, "RandomBrightness"):
        images = tf.keras.layers.RandomBrightness(0.15, value_range=(0.0, 255.0))(images, training=True)
    images = tf.map_fn(lambda image: color_jitter(tf, image), images, fn_output_signature=tf.float32)
    images = random_perspective(tf, images)
    images = random_shadow(tf, images)
    images = random_blur(tf, images)
    images = random_motion_blur(tf, images)
    images = add_gaussian_noise(tf, images)
    if args.use_clahe:
        images = apply_clahe(tf, images)
    return images


def color_jitter(tf: Any, image: Any):
    image = tf.image.random_hue(image / 255.0, 0.025)
    image = tf.image.random_saturation(image, 0.86, 1.16)
    return tf.clip_by_value(image * 255.0, 0.0, 255.0)


def add_gaussian_noise(tf: Any, images: Any):
    return tf.cond(
        tf.random.uniform(()) < 0.28,
        lambda: images + tf.random.normal(tf.shape(images), mean=0.0, stddev=5.5),
        lambda: images,
    )


def random_blur(tf: Any, images: Any):
    return tf.cond(
        tf.random.uniform(()) < 0.22,
        lambda: tf.nn.avg_pool2d(images, ksize=3, strides=1, padding="SAME"),
        lambda: images,
    )


def random_motion_blur(tf: Any, images: Any):
    def blur():
        kernel = tf.reshape(tf.ones([5], dtype=tf.float32) / 5.0, [1, 5, 1, 1])
        kernel = tf.tile(kernel, [1, 1, 3, 1])
        return tf.nn.depthwise_conv2d(images, kernel, strides=[1, 1, 1, 1], padding="SAME")

    return tf.cond(tf.random.uniform(()) < 0.18, blur, lambda: images)


def random_shadow(tf: Any, images: Any):
    def shadow_one(image):
        height = tf.shape(image)[0]
        width = tf.shape(image)[1]
        x = tf.range(width, dtype=tf.float32)[None, :]
        y = tf.range(height, dtype=tf.float32)[:, None]
        slope = tf.random.uniform([], -1.2, 1.2)
        intercept = tf.random.uniform([], 0.2 * tf.cast(width, tf.float32), 0.8 * tf.cast(width, tf.float32))
        mask = tf.cast(x + slope * y > intercept, tf.float32)[..., None]
        darkness = tf.random.uniform([], 0.68, 0.88)
        return image * (mask * darkness + (1.0 - mask))

    return tf.cond(
        tf.random.uniform(()) < 0.25,
        lambda: tf.map_fn(shadow_one, images, fn_output_signature=tf.float32),
        lambda: images,
    )


def random_perspective(tf: Any, images: Any):
    batch = tf.shape(images)[0]
    transforms = tf.concat(
        [
            tf.ones([batch, 1]),
            tf.random.uniform([batch, 1], -0.035, 0.035),
            tf.random.uniform([batch, 1], -6.0, 6.0),
            tf.random.uniform([batch, 1], -0.035, 0.035),
            tf.ones([batch, 1]),
            tf.random.uniform([batch, 1], -6.0, 6.0),
            tf.random.uniform([batch, 1], -0.0005, 0.0005),
            tf.random.uniform([batch, 1], -0.0005, 0.0005),
        ],
        axis=1,
    )
    return tf.cond(
        tf.random.uniform(()) < 0.22,
        lambda: tf.raw_ops.ImageProjectiveTransformV3(
            images=images,
            transforms=transforms,
            output_shape=tf.constant([224, 224], dtype=tf.int32),
            interpolation="BILINEAR",
            fill_mode="REFLECT",
            fill_value=0.0,
        ),
        lambda: images,
    )


def apply_clahe(tf: Any, images: Any):
    def clahe_numpy(batch):
        try:
            import cv2
        except Exception:
            return batch.astype(np.float32)
        output = []
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        for image in batch.astype(np.uint8):
            lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
            lab[:, :, 0] = clahe.apply(lab[:, :, 0])
            output.append(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))
        return np.asarray(output, dtype=np.float32)

    enhanced = tf.numpy_function(clahe_numpy, [images], tf.float32)
    enhanced.set_shape(images.shape)
    return enhanced


def maybe_mixup(tf: Any, images: Any, labels: Any, probability: float):
    def mix():
        batch = tf.shape(images)[0]
        indices = tf.random.shuffle(tf.range(batch))
        lam = tf.random.uniform([batch, 1, 1, 1], 0.35, 0.85)
        label_lam = tf.reshape(lam[:, 0, 0, 0], [batch, 1])
        return images * lam + tf.gather(images, indices) * (1.0 - lam), labels * label_lam + tf.gather(labels, indices) * (1.0 - label_lam)

    return tf.cond(tf.random.uniform(()) < probability, mix, lambda: (images, labels))


def maybe_cutmix(tf: Any, images: Any, labels: Any, probability: float):
    def cutmix():
        batch = tf.shape(images)[0]
        indices = tf.random.shuffle(tf.range(batch))
        shuffled_images = tf.gather(images, indices)
        shuffled_labels = tf.gather(labels, indices)
        lam = tf.random.uniform([], 0.35, 0.75)
        cut_ratio = tf.sqrt(1.0 - lam)
        cut_w = tf.cast(224.0 * cut_ratio, tf.int32)
        cut_h = tf.cast(224.0 * cut_ratio, tf.int32)
        cx = tf.random.uniform([], 0, 224, dtype=tf.int32)
        cy = tf.random.uniform([], 0, 224, dtype=tf.int32)
        x1 = tf.clip_by_value(cx - cut_w // 2, 0, 224)
        x2 = tf.clip_by_value(cx + cut_w // 2, 0, 224)
        y1 = tf.clip_by_value(cy - cut_h // 2, 0, 224)
        y2 = tf.clip_by_value(cy + cut_h // 2, 0, 224)
        yy, xx = tf.meshgrid(tf.range(224), tf.range(224), indexing="ij")
        box = tf.cast((xx >= x1) & (xx < x2) & (yy >= y1) & (yy < y2), tf.float32)[None, ..., None]
        mixed_images = images * (1.0 - box) + shuffled_images * box
        box_area = tf.cast((x2 - x1) * (y2 - y1), tf.float32) / float(224 * 224)
        mixed_labels = labels * (1.0 - box_area) + shuffled_labels * box_area
        return mixed_images, mixed_labels

    return tf.cond(tf.random.uniform(()) < probability, cutmix, lambda: (images, labels))


def build_model(tf: Any, num_classes: int, dropout: float):
    inputs = tf.keras.Input(shape=(224, 224, 3), name="image")
    backbone = tf.keras.applications.EfficientNetV2B3(
        include_top=False,
        weights="imagenet",
        input_tensor=inputs,
        include_preprocessing=True,
    )
    backbone.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D(name="global_average_pooling")(backbone.output)
    x = tf.keras.layers.Dropout(dropout, name="classifier_dropout")(x)
    outputs = tf.keras.layers.Dense(num_classes, activation="softmax", dtype="float32", name="problem_probabilities")(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs, name="harvestify_efficientnetv2b3")


def set_backbone_trainable(model: Any, trainable: bool) -> None:
    for layer in model.layers:
        layer.trainable = trainable


def compile_model(tf: Any, model: Any, learning_rate: float, weight_decay: float, clipnorm: float, label_smoothing: float) -> None:
    optimizer = tf.keras.optimizers.AdamW(learning_rate=learning_rate, weight_decay=weight_decay, clipnorm=clipnorm)
    model.compile(
        optimizer=optimizer,
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=label_smoothing),
        metrics=[
            tf.keras.metrics.CategoricalAccuracy(name="accuracy"),
            tf.keras.metrics.TopKCategoricalAccuracy(k=3, name="top3_accuracy"),
        ],
    )


def callbacks(tf: Any, checkpoint_path: Path, log_dir: Path, patience: int) -> list[Any]:
    return [
        tf.keras.callbacks.EarlyStopping(monitor="val_accuracy", mode="max", patience=patience, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.35, patience=max(2, patience // 2), min_lr=1e-7),
        tf.keras.callbacks.ModelCheckpoint(checkpoint_path, monitor="val_accuracy", mode="max", save_best_only=True),
        tf.keras.callbacks.TensorBoard(log_dir=str(log_dir), histogram_freq=1),
    ]


def build_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        labels.extend([index] * len([path for path in (train_dir / class_name).iterdir() if path.is_file()]))
    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=np.asarray(labels))
    return {index: float(weight) for index, weight in enumerate(weights)}


def evaluate(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(np.argmax(labels.numpy(), axis=1).tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "precision_macro": round(float(precision_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "recall_macro": round(float(recall_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "top1_accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "classification_report": classification_report(y_true_array, y_pred, target_names=class_names, output_dict=True, zero_division=0),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy(matrix, class_names),
    }


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict[str, Any]]:
    rows = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        rows.append({"class_name": class_name, "correct": correct, "total": total, "accuracy": round(correct / total, 6) if total else 0.0})
    return rows


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [{"true_class": class_names[row_index], **{class_names[col_index]: value for col_index, value in enumerate(row)}} for row_index, row in enumerate(matrix)]


def classification_report_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for label, values in report.items():
        if isinstance(values, dict):
            rows.append({"label": label, **values})
    return rows


if __name__ == "__main__":
    main()

```

## app/training/evaluate_model.py

```python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.preprocessing import label_binarize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import class_names_from_indices, read_class_indices, write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a Harvestify crop problem model on untouched test data.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", required=True, type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--output-dir", default=Path("artifacts/problem_evaluation"), type=Path)
    parser.add_argument("--batch-size", default=32, type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    config = read_json(args.preprocessing_config)
    image_size = int(config.get("image_size", [224, 224])[0])
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.test_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    dataset = apply_preprocessing(tf, dataset, config).prefetch(tf.data.AUTOTUNE)
    model = tf.keras.models.load_model(args.model_path, compile=False)
    metrics = evaluate(model, dataset, class_names)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.output_dir / "metrics.json", metrics)
    write_csv(args.output_dir / "per_class_accuracy.csv", metrics["per_class_accuracy"])
    write_csv(args.output_dir / "confusion_matrix.csv", confusion_matrix_rows(metrics["confusion_matrix"], class_names))
    write_csv(args.output_dir / "common_confusions.csv", metrics["common_confusions"])
    write_csv(args.output_dir / "classification_report.csv", classification_report_rows(metrics["classification_report"]))
    write_curve_plots(args.output_dir, metrics)
    print(f"Accuracy: {metrics['accuracy']}")
    print(f"Macro F1: {metrics['macro_f1']}")
    print(f"Top-3 accuracy: {metrics['top3_accuracy']}")


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        return json.load(input_file)


def apply_preprocessing(tf: Any, dataset: Any, config: dict[str, Any]) -> Any:
    if config.get("preprocessing_inside_model", False):
        return dataset
    preprocessing_name = config.get("preprocessing_function")
    if not preprocessing_name:
        if config.get("input_pixel_range") == "0_1":
            return dataset.map(lambda images, labels: (images / 255.0, labels), num_parallel_calls=tf.data.AUTOTUNE)
        return dataset
    module = getattr(tf.keras.applications, preprocessing_name)
    return dataset.map(lambda images, labels: (module.preprocess_input(images), labels), num_parallel_calls=tf.data.AUTOTUNE)


def evaluate(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(labels.numpy().tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    y_binary = label_binarize(y_true_array, classes=np.arange(len(class_names)))
    roc_payload = curve_payload(y_binary, prob_array)
    pr_payload = precision_recall_payload(y_binary, prob_array)
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "precision_macro": round(float(precision_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "recall_macro": round(float(recall_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "top1_accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "classification_report": classification_report(
            y_true_array,
            y_pred,
            target_names=class_names,
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy(matrix, class_names),
        "common_confusions": common_confusions(matrix, class_names),
        "roc_curve": roc_payload,
        "precision_recall_curve": pr_payload,
    }


def curve_payload(y_binary: np.ndarray, probabilities: np.ndarray) -> dict[str, Any]:
    fpr, tpr, _ = roc_curve(y_binary.ravel(), probabilities.ravel())
    try:
        auc_value = roc_auc_score(y_binary, probabilities, average="micro", multi_class="ovr")
    except ValueError:
        auc_value = 0.0
    return {
        "micro_auc": round(float(auc_value), 6),
        "fpr": [round(float(value), 6) for value in fpr.tolist()],
        "tpr": [round(float(value), 6) for value in tpr.tolist()],
    }


def precision_recall_payload(y_binary: np.ndarray, probabilities: np.ndarray) -> dict[str, Any]:
    precision, recall, _ = precision_recall_curve(y_binary.ravel(), probabilities.ravel())
    try:
        average_precision = average_precision_score(y_binary, probabilities, average="micro")
    except ValueError:
        average_precision = 0.0
    return {
        "micro_average_precision": round(float(average_precision), 6),
        "precision": [round(float(value), 6) for value in precision.tolist()],
        "recall": [round(float(value), 6) for value in recall.tolist()],
    }


def write_curve_plots(output_dir: Path, metrics: dict[str, Any]) -> None:
    import matplotlib.pyplot as plt

    roc = metrics["roc_curve"]
    plt.figure(figsize=(7, 6))
    plt.plot(roc["fpr"], roc["tpr"], label=f"micro AUC={roc['micro_auc']}")
    plt.plot([0, 1], [0, 1], linestyle="--", color="gray")
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("ROC Curve")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_dir / "roc_curve.png", dpi=160)
    plt.close()

    pr = metrics["precision_recall_curve"]
    plt.figure(figsize=(7, 6))
    plt.plot(pr["recall"], pr["precision"], label=f"micro AP={pr['micro_average_precision']}")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Precision-Recall Curve")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_dir / "precision_recall_curve.png", dpi=160)
    plt.close()


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "class_name": class_name,
            "correct": int(matrix[index, index]),
            "total": int(matrix[index].sum()),
            "accuracy": round(float(matrix[index, index] / matrix[index].sum()), 6) if matrix[index].sum() else 0.0,
        }
        for index, class_name in enumerate(class_names)
    ]


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 30) -> list[dict[str, Any]]:
    rows = []
    for true_index, row in enumerate(matrix):
        for predicted_index, count in enumerate(row):
            if true_index != predicted_index and count:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[predicted_index],
                        "count": int(count),
                        "focus_issue": focus_issue(class_names[true_index], class_names[predicted_index]),
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def focus_issue(true_class: str, predicted_class: str) -> str:
    text = f"{true_class} {predicted_class}".lower()
    if "rust" in text and "blight" in text:
        return "rust_vs_blight"
    if "viral" in text or "yellow_leaf_curl" in text or "mosaic" in text and "bacterial" in text:
        return "viral_vs_bacterial"
    if "grape" in predicted_class.lower() and "grape" not in true_class.lower():
        return "wrong_grape_prediction"
    if "strawberry" in predicted_class.lower() and "strawberry" not in true_class.lower():
        return "wrong_strawberry_prediction"
    return ""


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


def classification_report_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for label, values in report.items():
        if isinstance(values, dict):
            rows.append({"label": label, **values})
    return rows


if __name__ == "__main__":
    main()

```

## app/training/export_model.py

```python
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Harvestify Keras model to SavedModel, TFLite, and ONNX.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--output-dir", default=Path("artifacts/production_exports"), type=Path)
    parser.add_argument("--tflite-float16", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    args.output_dir.mkdir(parents=True, exist_ok=True)
    model = tf.keras.models.load_model(args.model_path, compile=False)

    saved_model_dir = args.output_dir / "saved_model"
    if saved_model_dir.exists():
        shutil.rmtree(saved_model_dir)
    export_saved_model(model, saved_model_dir)

    tflite_path = args.output_dir / "best_model.tflite"
    export_tflite(tf, saved_model_dir, tflite_path, args.tflite_float16)

    onnx_path = args.output_dir / "best_model.onnx"
    export_onnx(saved_model_dir, onnx_path)

    print(f"SavedModel: {saved_model_dir}")
    print(f"TFLite: {tflite_path}")
    print(f"ONNX: {onnx_path if onnx_path.exists() else 'not exported'}")


def export_saved_model(model, output_dir: Path) -> None:
    if hasattr(model, "export"):
        model.export(output_dir)
    else:
        import tensorflow as tf
        tf.saved_model.save(model, output_dir)


def export_tflite(tf, saved_model_dir: Path, output_path: Path, float16: bool) -> None:
    converter = tf.lite.TFLiteConverter.from_saved_model(str(saved_model_dir))
    if float16:
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
        converter.target_spec.supported_types = [tf.float16]
    output_path.write_bytes(converter.convert())


def export_onnx(saved_model_dir: Path, output_path: Path) -> None:
    try:
        import tf2onnx  # noqa: F401
    except Exception:
        print("ONNX export skipped. Install tf2onnx to enable it: pip install tf2onnx")
        return

    command = [
        sys.executable,
        "-m",
        "tf2onnx.convert",
        "--saved-model",
        str(saved_model_dir),
        "--output",
        str(output_path),
        "--opset",
        "17",
    ]
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()

```

## app/training/disease_training_common.py

```python
from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass(frozen=True)
class ImageRecord:
    path: Path
    class_name: str
    sha256: str
    average_hash: str
    width: int
    height: int
    blur_score: float


def iter_image_paths(dataset_dir: Path) -> Iterable[Path]:
    for path in sorted(dataset_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def class_name_for_path(dataset_dir: Path, path: Path) -> str:
    return path.relative_to(dataset_dir).parts[0]


def safe_open_rgb(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            return image.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError):
        return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as image_file:
        for chunk in iter(lambda: image_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def average_hash(image: Image.Image, hash_size: int = 16) -> str:
    gray = image.convert("L").resize((hash_size, hash_size))
    pixels = np.asarray(gray, dtype=np.float32)
    bits = pixels > float(np.mean(pixels))
    packed = 0
    for bit in bits.flatten():
        packed = (packed << 1) | int(bit)
    return f"{packed:0{hash_size * hash_size // 4}x}"


def perceptual_hash(image: Image.Image, hash_size: int = 8, highfreq_factor: int = 4) -> str:
    """Compute a pHash without external dependencies.

    The implementation follows the standard pHash idea: resize, run a 2D DCT,
    keep the low-frequency block, and threshold against the median.
    """

    size = hash_size * highfreq_factor
    pixels = np.asarray(image.convert("L").resize((size, size)), dtype=np.float32)
    dct_rows = dct_1d(pixels)
    dct_values = dct_1d(dct_rows.T).T
    low_freq = dct_values[:hash_size, :hash_size]
    flattened = low_freq.flatten()
    median = float(np.median(flattened[1:])) if flattened.size > 1 else float(np.median(flattened))
    bits = flattened > median
    packed = 0
    for bit in bits:
        packed = (packed << 1) | int(bit)
    return f"{packed:0{hash_size * hash_size // 4}x}"


def dct_1d(values: np.ndarray) -> np.ndarray:
    n = values.shape[0]
    result = np.zeros_like(values, dtype=np.float32)
    factor = np.pi / (2.0 * n)
    scale_zero = np.sqrt(1.0 / n)
    scale_other = np.sqrt(2.0 / n)
    indices = np.arange(n, dtype=np.float32)
    for k in range(n):
      scale = scale_zero if k == 0 else scale_other
      basis = np.cos((2.0 * indices + 1.0) * k * factor)
      result[k] = scale * np.sum(values * basis[:, None], axis=0)
    return result


def hamming_distance_hex(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def laplacian_variance(image: Image.Image) -> float:
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    center = gray[1:-1, 1:-1]
    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - (4 * center)
    )
    return float(np.var(laplacian))


def scan_dataset(dataset_dir: Path, blur_threshold: float) -> tuple[list[ImageRecord], list[dict[str, Any]]]:
    records: list[ImageRecord] = []
    bad_files: list[dict[str, Any]] = []
    for path in iter_image_paths(dataset_dir):
        image = safe_open_rgb(path)
        if image is None:
            bad_files.append({"path": str(path), "reason": "corrupted_or_unreadable"})
            continue
        records.append(
            ImageRecord(
                path=path,
                class_name=class_name_for_path(dataset_dir, path),
                sha256=sha256_file(path),
                average_hash=average_hash(image),
                width=image.width,
                height=image.height,
                blur_score=laplacian_variance(image),
            )
        )
    return records, bad_files


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output_file:
        json.dump(data, output_file, indent=2, sort_keys=True)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def read_class_indices(path: Path) -> dict[str, int]:
    with path.open("r", encoding="utf-8") as class_file:
        data = json.load(class_file)
    return {str(class_name): int(index) for class_name, index in data.items()}


def class_names_from_indices(class_indices: dict[str, int]) -> list[str]:
    index_to_name = {index: class_name for class_name, index in class_indices.items()}
    return [index_to_name[index] for index in sorted(index_to_name)]

```

## app/training/PRODUCTION_DISEASE_MODEL_README.md

```markdown
# Harvestify Production Disease Model Pipeline

This pipeline is designed for real-world crop disease detection using multiple datasets instead of a single clean lab dataset.

## Dataset Sources

Download and manually verify class folders from:

- PlantVillage
- PlantDoc
- FieldPlant
- PlantWild, when available
- Rice Leaf Disease Dataset, optional
- Cassava Leaf Disease Dataset, optional
- Verified pest datasets such as IP102, optional for pest classes

Do not train only on white-background or lab-background images. Add real field/mobile images with natural lighting, blur, different angles, partial leaves, multiple leaves, and background noise.

## 1. Create Environment

```bat
conda create -n harvestify-train python=3.11 -y
conda activate harvestify-train
cd /d C:\Harvestify-modernized\app
python -m pip install --upgrade pip
pip install -r requirements-training.txt
```

## 2. Merge Datasets

```bat
python training\dataset_merge.py ^
  --source PlantVillage=C:\datasets\PlantVillage ^
  --source PlantDoc=C:\datasets\PlantDoc ^
  --source FieldPlant=C:\datasets\FieldPlant ^
  --source Rice=C:\datasets\RiceLeafDisease ^
  --output-dir C:\datasets\harvestify_merged_raw ^
  --class-map C:\datasets\class_map.json
```

`class_map.json` is optional. Use it when a dataset has class names that do not already match Harvestify names:

```json
{
  "Tomato Septoria leaf spot": "Tomato___Septoria_leaf_spot",
  "corn common rust": "Corn___Common_rust"
}
```

## 3. Clean, Deduplicate, Resize, and Balance

```bat
python training\dataset_cleaning.py ^
  --source-dir C:\datasets\harvestify_merged_raw ^
  --output-dir C:\datasets\harvestify_clean_224 ^
  --reports-dir artifacts\production_cleaning ^
  --target-size 224 ^
  --phash-distance-threshold 4 ^
  --max-images-per-class 2500 ^
  --route-blurry-to-unknown
```

This removes:

- corrupted images
- exact duplicates by SHA-256
- near duplicates by perceptual hashing
- unsupported classes
- very blurry images, unless routed to `Unknown___Blurry_image`

The output images are resized to `224 x 224`.

## 4. Stratified Split

```bat
python training\dataset_split.py ^
  --dataset-dir C:\datasets\harvestify_clean_224 ^
  --output-dir C:\datasets\harvestify_split ^
  --train-ratio 0.70 ^
  --val-ratio 0.15 ^
  --test-ratio 0.15
```

Output:

```text
harvestify_split/
  train/
  validation/
  test/
  class_indices.json
  split_summary.json
```

Keep `test/` untouched until final evaluation.

## 5. Train EfficientNetV2-B3

```bat
python training\train_production_model.py ^
  --split-dir C:\datasets\harvestify_split ^
  --output-dir artifacts\production_disease_model ^
  --epochs 35 ^
  --fine-tune-epochs 25 ^
  --batch-size 24 ^
  --mixed-precision ^
  --use-clahe
```

Training uses:

- EfficientNetV2-B3 pretrained on ImageNet
- frozen backbone phase
- full fine-tuning phase
- AdamW
- weight decay
- label smoothing
- dropout
- mixed precision
- gradient clipping
- EarlyStopping
- ReduceLROnPlateau
- ModelCheckpoint on validation accuracy
- TensorBoard logging
- class weights
- Random rotation, flips, zoom, crop-like geometric transforms, brightness/contrast, hue/saturation, Gaussian noise, Gaussian blur, motion blur, random shadow, random perspective, optional CLAHE, CutMix, MixUp

## 6. Calibrate Confidence

```bat
python training\calibrate_confidence.py ^
  --model-path artifacts\production_disease_model\final\best_model.keras ^
  --class-indices artifacts\production_disease_model\final\class_indices.json ^
  --preprocessing-config artifacts\production_disease_model\final\preprocessing_config.json ^
  --val-dir C:\datasets\harvestify_split\validation
```

Temperature scaling is saved into `preprocessing_config.json`.

## 7. Evaluate Unseen Test Data

```bat
python training\evaluate_model.py ^
  --model-path artifacts\production_disease_model\final\best_model.keras ^
  --class-indices artifacts\production_disease_model\final\class_indices.json ^
  --preprocessing-config artifacts\production_disease_model\final\preprocessing_config.json ^
  --test-dir C:\datasets\harvestify_split\test ^
  --output-dir artifacts\production_evaluation
```

Outputs:

- accuracy
- precision
- recall
- F1 score
- top-1 accuracy
- top-3 accuracy
- confusion matrix
- classification report
- ROC curve
- precision-recall curve
- per-class accuracy

## 8. Export Model

```bat
python training\export_model.py ^
  --model-path artifacts\production_disease_model\final\best_model.keras ^
  --output-dir artifacts\production_exports ^
  --tflite-float16
```

Exports:

- TensorFlow SavedModel
- TensorFlow Lite
- ONNX, when `tf2onnx` is installed

## 9. Install Into Harvestify

```bat
copy artifacts\production_disease_model\final\best_model.keras models\best_model.keras
copy artifacts\production_disease_model\final\class_indices.json models\class_indices.json
copy artifacts\production_disease_model\final\preprocessing_config.json models\preprocessing_config.json
```

Restart Flask:

```bat
python app.py
```

## Production Inference Rules

Harvestify uses this workflow:

```text
Upload Image
  -> Leaf validation
  -> Crop identification
  -> Crop-filtered disease classification
  -> confidence validation
  -> Grad-CAM heatmap
  -> disease information
  -> treatment and prevention
```

If crop confidence is low, Harvestify returns:

```text
Unable to identify the crop. Please upload a clearer image.
```

If disease confidence is below 80%, Harvestify returns:

```text
The disease cannot be identified confidently. Please upload a clearer, well-lit image.
```

Do not deploy a model until the untouched test set shows acceptable per-class accuracy for field-like images.

```

## app/templates/layout.html

```html
<!doctype html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{{ title }}</title>
  <link rel="shortcut icon" href="{{ url_for('static', filename='images/favicon.ico') }}">
  <script>
    (() => {
      const key = "harvestify-theme";
      const stored = localStorage.getItem(key);
      const systemTheme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      document.documentElement.dataset.theme = stored || systemTheme;
    })();
  </script>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <link href="{{ url_for('static', filename='css/app.css', v='20260629-history-clear') }}" rel="stylesheet">
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <nav class="navbar navbar-expand-lg navbar-dark app-navbar sticky-top">
    <div class="container">
      <a class="navbar-brand d-flex align-items-center gap-2" href="{{ url_for('home') }}">
        <img src="{{ url_for('static', filename='images/harvestify-logo.svg') }}" alt="Harvestify" class="brand-logo">
        <span>Harvestify</span>
      </a>
      <div class="navbar-actions">
        <button class="theme-toggle" type="button" data-theme-toggle aria-label="Switch to dark theme" aria-pressed="false">
          <span class="theme-toggle-track" aria-hidden="true">
            <span class="theme-toggle-thumb">
              <svg class="theme-icon theme-icon-sun" viewBox="0 0 24 24" focusable="false" aria-hidden="true">
                <path d="M12 18.5A6.5 6.5 0 1 1 12 5.5a6.5 6.5 0 0 1 0 13Zm0-2A4.5 4.5 0 1 0 12 7.5a4.5 4.5 0 0 0 0 9ZM11 1h2v3h-2V1Zm0 19h2v3h-2v-3ZM3.5 4.9l1.4-1.4L7 5.6 5.6 7 3.5 4.9Zm13.5 13.5 1.4-1.4 2.1 2.1-1.4 1.4-2.1-2.1ZM1 11h3v2H1v-2Zm19 0h3v2h-3v-2ZM3.5 19.1 5.6 17 7 18.4l-2.1 2.1-1.4-1.4ZM17 5.6l2.1-2.1 1.4 1.4L18.4 7 17 5.6Z"/>
              </svg>
              <svg class="theme-icon theme-icon-moon" viewBox="0 0 24 24" focusable="false" aria-hidden="true">
                <path d="M21 14.6A8.6 8.6 0 0 1 9.4 3a8.6 8.6 0 1 0 11.6 11.6ZM4.8 12A7.2 7.2 0 0 1 10 5.1a10.6 10.6 0 0 0 8.9 8.9A7.2 7.2 0 1 1 4.8 12Z"/>
              </svg>
            </span>
          </span>
        </button>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav" aria-controls="mainNav" aria-expanded="false" aria-label="Toggle navigation">
          <span class="navbar-toggler-icon"></span>
        </button>
      </div>
      <div class="collapse navbar-collapse" id="mainNav">
        <ul class="navbar-nav ms-auto align-items-lg-center">
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint == 'home' %} active{% endif %}" href="{{ url_for('home') }}" {% if request.endpoint == 'home' %}aria-current="page"{% endif %}>Dashboard</a>
          </li>
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint in ['crop_recommend', 'crop_prediction'] %} active{% endif %}" href="{{ url_for('crop_recommend') }}" {% if request.endpoint in ['crop_recommend', 'crop_prediction'] %}aria-current="page"{% endif %}>Crop</a>
          </li>
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint in ['fertilizer_recommendation', 'fert_recommend'] %} active{% endif %}" href="{{ url_for('fertilizer_recommendation') }}" {% if request.endpoint in ['fertilizer_recommendation', 'fert_recommend'] %}aria-current="page"{% endif %}>Fertilizer</a>
          </li>
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint == 'disease_prediction' %} active{% endif %}" href="{{ url_for('disease_prediction') }}" {% if request.endpoint == 'disease_prediction' %}aria-current="page"{% endif %}>Disease</a>
          </li>
        </ul>
      </div>
    </div>
  </nav>

  <main id="main-content" class="page-shell">
    {% block body %}{% endblock %}
  </main>

  <footer class="app-footer py-4">
    <div class="container d-flex flex-column flex-md-row justify-content-between gap-2">
      <span>Harvestify agriculture intelligence</span>
      <span>For decision support only. Verify critical farm decisions with an expert.</span>
    </div>
  </footer>

  <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
  <script src="{{ url_for('static', filename='js/app.js', v='20260629-history-clear') }}"></script>
  {% block scripts %}{% endblock %}
</body>
</html>

```

## app/templates/index.html

```html
{% extends "layout.html" %}
{% block body %}
<section class="dashboard-band">
  <div class="container py-5">
    <div class="row align-items-center g-4">
      <div class="col-lg-7">
        <p class="eyebrow mb-2">Agriculture decision support</p>
        <h1 class="display-title">Harvestify Dashboard</h1>
        <p class="lead text-secondary mb-4">
          Recommend crops, balance nutrients, and screen plant leaf images with safer validation gates.
        </p>
        <div class="d-flex flex-wrap gap-2">
          <a class="btn btn-primary" href="{{ url_for('crop_recommend') }}" data-ripple>Start crop check</a>
          <a class="btn btn-outline-primary" href="{{ url_for('disease_prediction') }}" data-ripple>Upload leaf image</a>
        </div>
      </div>
      <div class="col-lg-5">
        <div class="status-panel{% if not debug_mode %} product-panel{% endif %}">
          {% if debug_mode %}
            <h2 class="panel-title">Runtime Status</h2>
            {% for name, status in model_status.items() %}
              <div class="status-row">
                <span class="text-capitalize">{{ name }}</span>
                {% if status.available %}
                  <span class="badge text-bg-success">Ready</span>
                {% else %}
                  <span class="badge text-bg-warning">Needs attention</span>
                {% endif %}
              </div>
              {% if status.error %}
                <p class="small text-secondary mb-3">{{ status.error }}</p>
              {% endif %}
            {% endfor %}
          {% else %}
            <p class="eyebrow mb-2">Decision workspace</p>
            <h2 class="panel-title">Plan with cleaner field insights</h2>
            <p class="text-secondary mb-3">
              Move from soil readings to crop, fertilizer, and leaf-image guidance in one focused dashboard.
            </p>
            <div class="status-row">
              <span>Crop planning</span>
              <span class="badge text-bg-success">Available</span>
            </div>
            <div class="status-row">
              <span>Nutrient guidance</span>
              <span class="badge text-bg-success">Available</span>
            </div>
            <div class="status-row">
              <span>Leaf screening</span>
              <span class="badge text-bg-success">Available</span>
            </div>
          {% endif %}
        </div>
      </div>
    </div>
  </div>
</section>

<section class="container py-5">
  <div class="dashboard-stat-grid mb-5" aria-label="Harvestify summary">
    <article class="summary-card">
      <span>Total Crops Supported</span>
      <strong>22</strong>
      <small>Crop-aware fertilizer targets</small>
    </article>
    <article class="summary-card">
      <span>Diseases Supported</span>
      <strong>38</strong>
      <small>Crop-filtered disease classes</small>
    </article>
    <article class="summary-card">
      <span>Model Accuracy</span>
      <strong>Evaluate</strong>
      <small>Use the included test scripts</small>
    </article>
    <article class="summary-card">
      <span>Predictions Made</span>
      <strong data-history-count>0</strong>
      <small>Stored locally on this browser</small>
    </article>
  </div>

  <div class="row g-4">
    <div class="col-md-4">
      <article class="feature-card h-100">
        <img src="{{ url_for('static', filename='images/s3.jpg') }}" alt="Crop field" class="feature-img" loading="lazy">
        <div class="p-4">
          <h2>Crop Recommendation</h2>
          <p>Use soil nutrients, pH, rainfall, and live weather to suggest a crop.</p>
          <a class="stretched-link" href="{{ url_for('crop_recommend') }}">Open crop tool</a>
        </div>
      </article>
    </div>
    <div class="col-md-4">
      <article class="feature-card h-100">
        <img src="{{ url_for('static', filename='images/s2.jpg') }}" alt="Fertilizer planning" class="feature-img" loading="lazy">
        <div class="p-4">
          <h2>Fertilizer Suggestion</h2>
          <p>Compare current NPK values with crop targets and get nutrient guidance.</p>
          <a class="stretched-link" href="{{ url_for('fertilizer_recommendation') }}">Open fertilizer tool</a>
        </div>
      </article>
    </div>
    <div class="col-md-4">
      <article class="feature-card h-100">
        <img src="{{ url_for('static', filename='images/s4.jpg') }}" alt="Plant leaf inspection" class="feature-img" loading="lazy">
        <div class="p-4">
          <h2>Disease Detection</h2>
          <p>Screen uploaded plant images with clear confidence guidance.</p>
          <a class="stretched-link" href="{{ url_for('disease_prediction') }}">Open disease tool</a>
        </div>
      </article>
    </div>
  </div>
</section>

<section class="container pb-5">
  <div class="history-section">
    <div class="history-header">
      <div>
        <p class="eyebrow mb-2">Local activity</p>
        <h2 class="section-heading mb-1">Recent Predictions</h2>
        <p class="text-secondary mb-0" data-history-status>Prediction history is saved only in this browser.</p>
      </div>
      <button class="btn btn-outline-danger btn-sm" type="button" data-clear-history data-ripple>Clear history</button>
    </div>
    <div class="history-grid" data-prediction-history-list>
      <div class="history-empty">
        <strong>No predictions yet.</strong>
        <span>Your crop, fertilizer, and disease results will appear here after you run a check.</span>
      </div>
    </div>
    <div class="history-detail d-none" data-history-detail aria-live="polite"></div>
  </div>
</section>
{% endblock %}

```

## app/templates/crop.html

```html
{% extends "layout.html" %}
{% block body %}
<section class="tool-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-xl-9">
        <div class="tool-header">
          <p class="eyebrow mb-2">Crop planning</p>
          <h1>Crop Recommendation</h1>
          <p>Enter soil readings and location details to estimate a suitable crop.</p>
        </div>

        {% if debug_mode %}
          {% if weather_enabled %}
            <div class="alert alert-info weather-status-card" role="status">
              Developer mode: live weather integration is enabled.
            </div>
          {% else %}
            <div class="alert alert-warning weather-status-card" role="status">
              Developer mode: live weather integration is disabled.
            </div>
          {% endif %}
        {% endif %}

        <form class="tool-card" method="post" action="{{ url_for('crop_prediction') }}" data-loading-form novalidate>
          <div class="row g-3">
            <div class="col-md-4">
              <label class="form-label" for="nitrogen">Nitrogen</label>
              <input class="form-control" id="nitrogen" name="nitrogen" type="number" min="0" max="300" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="phosphorous">Phosphorous</label>
              <input class="form-control" id="phosphorous" name="phosphorous" type="number" min="0" max="300" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="pottasium">Potassium</label>
              <input class="form-control" id="pottasium" name="pottasium" type="number" min="0" max="300" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="ph">Soil pH</label>
              <input class="form-control" id="ph" name="ph" type="number" min="0" max="14" step="0.1" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="rainfall">Rainfall (mm)</label>
              <input class="form-control" id="rainfall" name="rainfall" type="number" min="0.01" max="5000" step="0.1" required>
            </div>
            <div class="col-12">
              <div class="location-picker" data-location-picker data-debug-mode="{{ 'true' if debug_mode else 'false' }}" data-locations='{{ (locations|default({}))|tojson }}'>
                <div class="location-picker-header">
                  <div>
                    <h2>Weather location</h2>
                    <p>Choose an agricultural region so weather lookup uses City, State, India.</p>
                  </div>
                  <div class="location-picker-actions">
                    <span class="location-badge d-none" data-location-badge></span>
                    <button class="btn btn-outline-primary btn-sm" type="button" data-use-location data-ripple>
                      Use My Current Location
                    </button>
                  </div>
                </div>

                <div class="row g-3">
                  <div class="col-md-6">
                    <label class="form-label" for="state-search">State *</label>
                    <div class="searchable-select" data-searchable-state>
                      <span class="field-icon" aria-hidden="true">
                        <svg viewBox="0 0 24 24"><path d="M12 2 4 5.5v6.8c0 5 3.4 9.5 8 10.7 4.6-1.2 8-5.7 8-10.7V5.5L12 2Zm0 2.2 6 2.6v5.5c0 3.8-2.4 7.3-6 8.4-3.6-1.1-6-4.6-6-8.4V6.8l6-2.6Z"/></svg>
                      </span>
                      <input class="form-control searchable-input" id="state-search" type="search" placeholder="Select State" autocomplete="off" data-state-search aria-autocomplete="list" aria-expanded="false" aria-controls="state-options" required>
                      <input type="hidden" name="state" data-state-value required>
                      <div class="searchable-options" id="state-options" data-state-options role="listbox"></div>
                    </div>
                    <div class="form-text">Please select your State.</div>
                  </div>

                  <div class="col-md-6">
                    <label class="form-label" for="city-search">City / Agricultural Region *</label>
                    <div class="searchable-select" data-searchable-city>
                      <span class="field-icon" aria-hidden="true">
                        <svg viewBox="0 0 24 24"><path d="M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7Zm0 10.1A3.1 3.1 0 1 1 12 5.9a3.1 3.1 0 0 1 0 6.2Z"/></svg>
                      </span>
                      <input class="form-control searchable-input" id="city-search" type="search" placeholder="Select Agricultural City" autocomplete="off" data-city-search aria-autocomplete="list" aria-expanded="false" aria-controls="city-options" disabled required>
                      <input type="hidden" name="city" data-city-value required>
                      <div class="searchable-options" id="city-options" data-city-options role="listbox"></div>
                    </div>
                    <div class="form-text">The city list updates after selecting a state.</div>
                  </div>
                </div>

                <div class="location-message d-none" data-location-message role="alert"></div>
              </div>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="temperature">Temperature (&deg;C)</label>
              <input class="form-control" id="temperature" name="temperature" type="number" min="-20" max="60" step="0.1" {% if not weather_enabled %}required{% endif %}>
              <div class="form-text">Used with soil readings to improve crop suitability.</div>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="humidity">Humidity (%)</label>
              <input class="form-control" id="humidity" name="humidity" type="number" min="0" max="100" step="0.1" {% if not weather_enabled %}required{% endif %}>
              <div class="form-text">Use a recent field or local weather reading.</div>
            </div>
          </div>
          <div class="form-actions">
            <button class="btn btn-primary" type="submit" data-ripple>
              <span class="spinner-border spinner-border-sm d-none" aria-hidden="true"></span>
              Recommend crop
            </button>
            <button class="btn btn-outline-secondary" type="reset" data-ripple>Reset</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</section>
{% endblock %}

```

## app/templates/crop-result.html

```html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-8">
        <div class="result-card prediction-result-card">
          {% if result.status == "success" %}
            <span class="badge text-bg-success mb-3">Success</span>
            <h1>Recommended crop: {{ result.prediction|title }}</h1>
            {% if debug_mode and result.weather_status_message %}
              <div class="alert {% if result.weather_source == 'openweather' %}alert-info{% elif result.weather_source == 'manual_fallback' %}alert-warning{% else %}alert-success{% endif %} mt-3" role="status">
                {{ result.weather_status_message }}
                {% if result.weather_fallback_reason %}
                  <span class="d-block small mt-1">{{ result.weather_fallback_reason }}</span>
                {% endif %}
              </div>
            {% endif %}
            <div class="row g-3 mt-3">
              <div class="col-sm-4">
                <div class="metric-box">
                  <span>State</span>
                  <strong>{{ result.state }}</strong>
                </div>
              </div>
              <div class="col-sm-4">
                <div class="metric-box">
                  <span>City</span>
                  <strong>{{ result.city }}</strong>
                </div>
              </div>
              {% if debug_mode %}
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Weather query</span>
                    <strong>{{ result.weather_query }}</strong>
                  </div>
                </div>
              {% endif %}
              <div class="col-sm-4">
                <div class="metric-box">
                  <span>Temperature</span>
                  <strong>{{ result.temperature }} C</strong>
                </div>
              </div>
              <div class="col-sm-4">
                <div class="metric-box">
                  <span>Humidity</span>
                  <strong>{{ result.humidity }}%</strong>
                </div>
              </div>
              {% if debug_mode %}
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Weather source</span>
                    <strong>{{ result.weather_source|replace("_", " ")|title }}</strong>
                  </div>
                </div>
              {% endif %}
            </div>
          {% else %}
            <span class="badge text-bg-warning mb-3">Action needed</span>
            <h1>{{ result.message }}</h1>
            {% if result.errors %}
              <ul class="error-list">
                {% for error in result.errors %}
                  <li>{{ error }}</li>
                {% endfor %}
              </ul>
            {% endif %}
          {% endif %}

          <div class="form-actions">
            <a class="btn btn-primary" href="{{ url_for('crop_recommend') }}" data-ripple>Run another check</a>
            <a class="btn btn-outline-secondary" href="{{ url_for('home') }}" data-ripple>Dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}
{% block scripts %}
  {% if result.status == "success" %}
    <script type="application/json" id="prediction-history-record">
      {{ {
        "type": "Crop",
        "status": result.status,
        "crop": result.prediction|title,
        "title": "Recommended crop: " ~ (result.prediction|title),
        "confidence": none,
        "confidenceStatus": "recommendation",
        "message": "Location: " ~ result.city ~ ", " ~ result.state ~ ", temperature: " ~ result.temperature ~ " C, humidity: " ~ result.humidity ~ "%"
      }|tojson }}
    </script>
  {% endif %}
{% endblock %}

```

## app/templates/disease.html

```html
{% extends "layout.html" %}
{% block body %}
<section class="tool-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-xl-9">
        <div class="tool-header">
          <p class="eyebrow mb-2">Leaf image screening</p>
          <h1>Disease Detection</h1>
          <p>Upload a clear close-up image of a single leaf. Use natural daylight, avoid blurry or dark images, and make sure disease symptoms are visible.</p>
        </div>

        <div class="alert alert-info" role="alert">
          Supported files: JPG, JPEG, PNG, WEBP. Maximum size: {{ max_upload_mb }} MB.
        </div>
        {% if debug_mode %}
          <div class="alert alert-warning" role="alert">
            Developer mode: camera availability depends on the browser security context.
          </div>
        {% endif %}
        <div class="alert alert-warning d-none" id="image-message" role="alert"></div>
        <div class="alert alert-success d-none" id="image-success" role="alert"></div>

        <form class="tool-card disease-capture-card" method="post" action="{{ url_for('disease_prediction') }}" enctype="multipart/form-data" data-loading-form data-disease-form data-max-upload-bytes="{{ max_upload_mb * 1024 * 1024 }}" novalidate>
          <input type="hidden" id="captured-image-data" name="captured_image_data">

          <div class="mb-4">
            <label class="form-label">Input Method</label>
            <div class="input-method-grid" role="radiogroup" aria-label="Disease image input method">
              <label class="input-method-card active" data-method-card="upload">
                <input class="form-check-input" type="radio" name="input_method" value="upload" checked data-input-method>
                <span class="method-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" focusable="false"><path d="M12 3 7.7 7.3l1.4 1.4L11 6.8V16h2V6.8l1.9 1.9 1.4-1.4L12 3Zm-7 12h2v3h10v-3h2v5H5v-5Z"/></svg>
                </span>
                <span>
                  <strong>Upload Image</strong>
                  <small>Choose an image from this device.</small>
                </span>
              </label>
              <label class="input-method-card" data-method-card="camera">
                <input class="form-check-input" type="radio" name="input_method" value="camera" data-input-method>
                <span class="method-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" focusable="false"><path d="M9 4 7.4 6H5a3 3 0 0 0-3 3v8a3 3 0 0 0 3 3h14a3 3 0 0 0 3-3V9a3 3 0 0 0-3-3h-2.4L15 4H9Zm3 14a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9Zm0-2a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z"/></svg>
                </span>
                <span>
                  <strong>Capture Image from Camera</strong>
                  <small>Use a webcam or mobile camera.</small>
                </span>
              </label>
            </div>
          </div>

          <div class="input-panel" data-input-panel="upload">
            <label class="form-label" for="inputfile">Upload plant or leaf image</label>
            <div class="upload-dropzone" data-upload-zone>
              <input class="upload-dropzone-input" id="inputfile" name="file" type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" data-image-input>
              <div class="upload-dropzone-content">
                <span class="upload-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" focusable="false"><path d="M12 3a6 6 0 0 1 5.9 5h.1a5 5 0 0 1 0 10h-4v-2h4a3 3 0 0 0 0-6h-1.8l-.2-1.1A4 4 0 0 0 8.3 8L7.7 9H6a3.5 3.5 0 0 0 0 7h4v2H6A5.5 5.5 0 0 1 6 7h.6A6 6 0 0 1 12 3Zm0 7 4 4-1.4 1.4L13 13.8V21h-2v-7.2l-1.6 1.6L8 14l4-4Z"/></svg>
                </span>
                <strong>Drag and drop a leaf image here</strong>
                <span>or click to browse JPG, JPEG, PNG, or WEBP files up to {{ max_upload_mb }} MB.</span>
              </div>
            </div>
            <div class="file-detail-strip d-none" data-file-details>
              <span data-file-name>-</span>
              <span data-file-size>-</span>
            </div>
          </div>

          <div class="input-panel d-none" data-input-panel="camera">
            <div class="camera-toolbar">
              <div>
                <label class="form-label" for="camera-facing">Camera</label>
                <select class="form-select" id="camera-facing" data-camera-facing>
                  <option value="environment">Rear camera</option>
                  <option value="user">Front camera</option>
                </select>
              </div>
              <div class="camera-actions">
                <button class="btn btn-primary" type="button" data-camera-open data-ripple>Open camera</button>
                <button class="btn btn-outline-primary" type="button" data-camera-switch data-ripple disabled>Switch camera</button>
                <button class="btn btn-outline-secondary" type="button" data-camera-close data-ripple disabled>Close camera</button>
              </div>
            </div>

            <div class="camera-stage mt-3">
              <video id="camera-preview" class="camera-preview" autoplay muted playsinline></video>
              <canvas id="camera-canvas" class="d-none"></canvas>
              <div class="camera-status" aria-live="polite" data-camera-status>Camera is closed.</div>
            </div>

            <div class="form-actions mt-3">
              <button class="btn btn-primary" type="button" data-camera-capture data-ripple disabled>Capture</button>
              <button class="btn btn-outline-primary" type="button" data-camera-use data-ripple disabled>Use Captured Image</button>
              <button class="btn btn-outline-secondary" type="button" data-camera-retake data-ripple disabled>Retake</button>
            </div>
          </div>

          <div class="preview-panel d-none" data-preview-panel>
            <div class="preview-grid">
              <img id="output-image" class="image-preview" alt="Selected plant image preview">
              <div class="preview-details">
                <h2 class="section-heading">Image Preview</h2>
                <dl>
                  <div>
                    <dt>Source</dt>
                    <dd data-preview-source>-</dd>
                  </div>
                  <div>
                    <dt>File name</dt>
                    <dd data-preview-name>-</dd>
                  </div>
                  <div>
                    <dt>Resolution</dt>
                    <dd data-preview-resolution>-</dd>
                  </div>
                  <div>
                    <dt>Timestamp</dt>
                    <dd data-preview-timestamp>-</dd>
                  </div>
                  <div>
                    <dt>Validation</dt>
                    <dd><span class="validation-pill" data-preview-status>Waiting for image</span></dd>
                  </div>
                </dl>
              </div>
            </div>
          </div>

          <div class="analysis-progress d-none" data-analysis-progress aria-live="polite">
            <div class="progress mb-3" role="progressbar" aria-label="Image analysis progress" aria-valuemin="0" aria-valuemax="100">
              <div class="progress-bar" data-progress-bar style="width: 0%"></div>
            </div>
            <ol>
              <li data-progress-step="1">Validating plant image...</li>
              <li data-progress-step="2">Checking image quality...</li>
              <li data-progress-step="3">Running disease prediction...</li>
            </ol>
          </div>

          <div class="form-actions">
            <button class="btn btn-primary" type="submit" data-submit-prediction data-ripple disabled>
              <span class="spinner-border spinner-border-sm d-none" aria-hidden="true"></span>
              Predict disease
            </button>
            <button class="btn btn-outline-primary" type="button" data-clear-image data-ripple disabled>Clear image</button>
            <button class="btn btn-outline-secondary" type="reset" data-preview-reset data-ripple>Reset</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</section>
{% endblock %}

```

## app/templates/disease-result.html

```html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-10">
        <div class="result-card prediction-result-card">
          {% if result.status == "success" %}
            {% if result.confidence_status == "high_confidence" %}
              <span class="confidence-badge confidence-high mb-3">High confidence</span>
            {% else %}
              <span class="confidence-badge confidence-medium mb-3">Review recommended</span>
            {% endif %}
            <h1>{{ result.diagnosis or result.disease_name }}</h1>
            <p class="text-secondary">
              Crop detected: {{ result.crop_detected }} · Problem type: {{ result.problem_type or "Disease" }}
            </p>

            {% if result.warning %}
              <div class="alert alert-warning">{{ result.warning }}</div>
            {% endif %}

            <div class="row g-3 my-3">
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Crop confidence</span>
                  <strong>{{ result.crop_confidence }}%</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Diagnosis confidence</span>
                  <strong>{{ result.confidence }}%</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Confidence status</span>
                  <strong>{{ result.confidence_status|replace("_", " ")|title }}</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Problem type</span>
                  <strong>{{ result.problem_type or "Disease" }}</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Image validation</span>
                  <strong>{{ result.image_confidence }}%</strong>
                </div>
              </div>
            </div>

            {% if result.gradcam_heatmap %}
              <div class="gradcam-panel my-4">
                <div>
                  <h2 class="section-heading">Leaf Focus Heatmap</h2>
                  <p class="text-secondary mb-0">Highlighted areas show where the prediction focused on the leaf image.</p>
                </div>
                <img src="{{ result.gradcam_heatmap }}" alt="Grad-CAM heatmap for disease prediction" class="gradcam-image">
              </div>
            {% endif %}

            {% if result.top_predictions %}
              <h2 class="section-heading">Top 3 Predictions</h2>
              <div class="top-prediction-list">
                {% for item in result.top_predictions %}
                  <article class="top-prediction-row">
                    <div>
                      <span>{{ item.diagnosis or item.disease_name }}</span>
                      <small>{{ item.crop_detected }} · {{ item.problem_type or "Disease" }}</small>
                    </div>
                    <div class="top-prediction-score">
                      <strong class="confidence-chip">{{ item.confidence }}%</strong>
                      <div class="prediction-meter" aria-hidden="true">
                        <span style="width: {{ item.confidence }}%"></span>
                      </div>
                    </div>
                  </article>
                {% endfor %}
              </div>
            {% endif %}

            {% if result.reason %}
              <h2 class="section-heading mt-4">Reason</h2>
              <p>{{ result.reason }}</p>
            {% endif %}

            <div class="row g-3 mt-3">
              {% if result.severity %}
                <div class="col-md-4">
                  <div class="metric-box">
                    <span>Disease severity</span>
                    <strong>{{ result.severity }}</strong>
                  </div>
                </div>
              {% endif %}
              {% if result.confidence_status %}
                <div class="col-md-4">
                  <div class="metric-box">
                    <span>Model confidence</span>
                    <strong>{{ result.confidence_status|replace("_", " ")|title }}</strong>
                  </div>
                </div>
              {% endif %}
              {% if result.problem_type %}
                <div class="col-md-4">
                  <div class="metric-box">
                    <span>Problem category</span>
                    <strong>{{ result.problem_type }}</strong>
                  </div>
                </div>
              {% endif %}
            </div>

            <div class="recommendation-sections mt-4">
              {% if result.symptoms_visible %}
                <section class="recommendation-section recommendation-balanced">
                  <div class="recommendation-section-header"><h3>Symptoms</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.symptoms_visible %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
              {% if result.causes %}
                <section class="recommendation-section recommendation-balanced">
                  <div class="recommendation-section-header"><h3>Causes</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.causes %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
              {% if result.organic_treatment %}
                <section class="recommendation-section recommendation-balanced">
                  <div class="recommendation-section-header"><h3>Organic Treatment</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.organic_treatment %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
              {% if result.chemical_treatment %}
                <section class="recommendation-section recommendation-high">
                  <div class="recommendation-section-header"><h3>Chemical Treatment</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.chemical_treatment %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
              {% if result.prevention_tips %}
                <section class="recommendation-section recommendation-balanced">
                  <div class="recommendation-section-header"><h3>Prevention Tips</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.prevention_tips %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
              {% if result.recommended_fertilizers %}
                <section class="recommendation-section recommendation-low">
                  <div class="recommendation-section-header"><h3>Recommended Fertilizers</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.recommended_fertilizers %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
              {% if result.recommended_pesticides %}
                <section class="recommendation-section recommendation-high">
                  <div class="recommendation-section-header"><h3>Recommended Pesticides</h3></div>
                  <ul class="recommendation-list">
                    {% for item in result.recommended_pesticides %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endif %}
            </div>

            {% if result.treatment and not result.organic_treatment and not result.chemical_treatment %}
              <h2 class="section-heading">Treatment and Prevention</h2>
              <ul class="recommendation-list">
                {% for item in result.treatment %}
                  <li>{{ item }}</li>
                {% endfor %}
              </ul>
            {% elif result.explanation_suppressed %}
              <div class="alert alert-info mt-4">
                Treatment details are shown only when prediction confidence is high enough.
              </div>
            {% endif %}
          {% else %}
            {% if result.status == "low_confidence_prediction" %}
              <span class="confidence-badge confidence-medium mb-3">Top 3 only</span>
              <h1>Problem could not be predicted confidently.</h1>
            {% elif result.status == "uncertain_prediction" %}
              <span class="confidence-badge confidence-low mb-3">Low confidence</span>
              <h1>Problem could not be predicted confidently.</h1>
            {% elif result.status == "unknown_prediction" %}
              <span class="confidence-badge confidence-medium mb-3">Unknown image</span>
              <h1>Unsupported or unclear image.</h1>
            {% elif result.status == "model_unavailable" %}
              <span class="confidence-badge confidence-low mb-3">Temporarily unavailable</span>
              <h1>Disease prediction is temporarily unavailable.</h1>
            {% else %}
              <span class="confidence-badge confidence-medium mb-3">Invalid image</span>
              <h1>Please upload only a clear plant or leaf image.</h1>
            {% endif %}

            <p class="text-secondary">{{ result.message }}</p>
            {% if result.warningMessage %}
              <div class="alert alert-warning">{{ result.warningMessage }}</div>
            {% endif %}
            {% if result.crop_detected %}
              <div class="row g-3 my-3">
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Crop detected</span>
                    <strong>{{ result.crop_detected }}</strong>
                  </div>
                </div>
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Crop confidence</span>
                    <strong>{{ result.crop_confidence }}%</strong>
                  </div>
                </div>
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Image validation</span>
                    <strong>{{ result.image_confidence }}%</strong>
                  </div>
                </div>
              </div>
            {% endif %}
            {% if result.problem_type %}
              <div class="metric-box my-3">
                <span>Problem type</span>
                <strong>{{ result.problem_type }}</strong>
              </div>
            {% endif %}
            {% if result.confidence %}
              <div class="metric-box my-3">
                <span>Prediction confidence</span>
                <strong>{{ result.confidence }}%</strong>
              </div>
            {% endif %}
            {% if result.top_predictions %}
              <h2 class="section-heading">Top 3 Possible Results</h2>
              <div class="top-prediction-list">
                {% for item in result.top_predictions %}
                  <article class="top-prediction-row">
                    <div>
                      <span>{{ item.diagnosis or item.disease_name }}</span>
                      <small>{{ item.crop_detected }} · {{ item.problem_type or "Disease" }}</small>
                    </div>
                    <div class="top-prediction-score">
                      <strong class="confidence-chip">{{ item.confidence }}%</strong>
                      <div class="prediction-meter" aria-hidden="true">
                        <span style="width: {{ item.confidence }}%"></span>
                      </div>
                    </div>
                  </article>
                {% endfor %}
              </div>
            {% endif %}
            {% if result.status in ["low_confidence_prediction", "uncertain_prediction", "unknown_crop", "unsupported_crop", "unknown_prediction"] %}
              <h2 class="section-heading mt-4">Tips for a Better Image</h2>
              <ul class="recommendation-list">
                <li>Upload a clear close-up image of a single leaf.</li>
                <li>Use natural daylight and avoid harsh shadows or flash glare.</li>
                <li>Keep the leaf in focus and make disease symptoms visible.</li>
                <li>Avoid distant crop-field photos, multiple unclear leaves, or non-leaf objects.</li>
              </ul>
            {% endif %}
            {% if result.errors %}
              <ul class="error-list">
                {% for error in result.errors %}
                  <li>{{ error }}</li>
                {% endfor %}
              </ul>
            {% endif %}
          {% endif %}

          <div class="form-actions">
            <a class="btn btn-primary" href="{{ url_for('disease_prediction') }}" data-ripple>Try another image</a>
            <a class="btn btn-outline-secondary" href="{{ url_for('home') }}" data-ripple>Dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}
{% block scripts %}
  {% if result.status in ["success", "low_confidence_prediction", "uncertain_prediction", "unknown_prediction"] %}
    <script type="application/json" id="prediction-history-record">
      {{ {
        "type": result.problem_type or "Disease",
        "status": result.status,
        "crop": result.crop_detected or "Unknown crop",
        "title": result.diagnosis or result.disease_name or "Crop problem prediction",
        "confidence": result.confidence or result.diseaseConfidence or 0,
        "confidenceStatus": result.confidence_status or result.confidenceStatus or result.status,
        "message": result.message,
        "top3": result.top_predictions or []
      }|tojson }}
    </script>
  {% endif %}
{% endblock %}

```

## app/static/js/app.js

```javascript
(() => {
  const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
  const themeStorageKey = "harvestify-theme";
  const historyStorageKey = "harvestify-prediction-history";
  const legacyHistoryStorageKeys = [
    "harvestify-history",
    "harvestifyPredictionHistory",
    "prediction-history",
    "predictionHistory",
  ];
  const pendingImageKey = "harvestify-pending-image";
  const historyLimit = 12;

  const cameraState = {
    stream: null,
    facingMode: "environment",
  };

  function qs(selector, root = document) {
    return root.querySelector(selector);
  }

  function qsa(selector, root = document) {
    return Array.from(root.querySelectorAll(selector));
  }

  function storageGet(key) {
    try {
      return localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function storageSet(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (error) {
      // Storage can be blocked in private browsing; the app should still work.
    }
  }

  function storageRemove(key) {
    try {
      localStorage.removeItem(key);
    } catch (error) {
      // Ignore storage failures so prediction forms keep working.
    }
  }

  function sessionGet(key) {
    try {
      return sessionStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function sessionSet(key, value) {
    try {
      sessionStorage.setItem(key, value);
    } catch (error) {
      // Large images can exceed storage quota. History will simply omit thumbnail.
    }
  }

  function sessionRemove(key) {
    try {
      sessionStorage.removeItem(key);
    } catch (error) {
      // Ignore session storage failures.
    }
  }

  function preferredTheme() {
    const stored = storageGet(themeStorageKey);
    if (stored === "light" || stored === "dark") return stored;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function applyTheme(theme, persist = true) {
    const nextTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = nextTheme;
    if (persist) storageSet(themeStorageKey, nextTheme);

    const toggle = qs("[data-theme-toggle]");
    if (toggle) {
      const isDark = nextTheme === "dark";
      toggle.setAttribute("aria-pressed", String(isDark));
      toggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
    }
  }

  function initializeTheme() {
    applyTheme(preferredTheme(), false);
    const toggle = qs("[data-theme-toggle]");
    if (toggle) {
      toggle.addEventListener("click", () => {
        const current = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
        applyTheme(current === "dark" ? "light" : "dark");
      });
    }

    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const syncSystemTheme = (event) => {
      if (!storageGet(themeStorageKey)) {
        applyTheme(event.matches ? "dark" : "light", false);
      }
    };
    if (media.addEventListener) {
      media.addEventListener("change", syncSystemTheme);
    } else if (media.addListener) {
      media.addListener(syncSystemTheme);
    }

    window.HarvestifyTheme = {
      getTheme: () => document.documentElement.dataset.theme,
      setTheme: (theme) => applyTheme(theme),
    };
  }

  function setMessage(message) {
    const box = qs("#image-message");
    if (!box) return;
    box.textContent = message;
    box.classList.toggle("d-none", !message);
  }

  function setSuccess(message) {
    const box = qs("#image-success");
    if (!box) return;
    box.textContent = message;
    box.classList.toggle("d-none", !message);
  }

  function clearNotifications() {
    setMessage("");
    setSuccess("");
  }

  function setPreviewStatus(message, tone = "info") {
    const status = qs("[data-preview-status]");
    if (!status) return;
    status.textContent = message;
    status.dataset.tone = tone;
  }

  function setCameraStatus(message) {
    const status = qs("[data-camera-status]");
    if (status) status.textContent = message;
  }

  function setSubmitEnabled(enabled) {
    const button = qs("[data-submit-prediction]");
    if (!button) return;
    button.disabled = !enabled;
    const clearButton = qs("[data-clear-image]");
    if (clearButton) clearButton.disabled = !enabled;
  }

  function maxUploadBytes() {
    const form = qs("[data-disease-form]");
    const configured = Number(form && form.dataset.maxUploadBytes);
    return Number.isFinite(configured) && configured > 0 ? configured : 5 * 1024 * 1024;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function updateFileDetails(file) {
    const strip = qs("[data-file-details]");
    const name = qs("[data-file-name]");
    const size = qs("[data-file-size]");
    if (!strip || !name || !size) return;
    strip.classList.toggle("d-none", !file);
    name.textContent = file ? file.name : "-";
    size.textContent = file ? formatBytes(file.size) : "-";
  }

  function setPreviewMeta({ source = "-", name = "-", resolution = "-", timestamp = "-" }) {
    const fields = {
      "[data-preview-source]": source,
      "[data-preview-name]": name,
      "[data-preview-resolution]": resolution,
      "[data-preview-timestamp]": timestamp,
    };

    Object.entries(fields).forEach(([selector, value]) => {
      const node = qs(selector);
      if (node) node.textContent = value;
    });
  }

  function clearPreview() {
    const preview = qs("#output-image");
    const panel = qs("[data-preview-panel]");
    if (preview) preview.removeAttribute("src");
    if (panel) panel.classList.add("d-none");
    setPreviewMeta({});
    setPreviewStatus("Waiting for image");
    setSubmitEnabled(false);
    updateFileDetails(null);
    const retakeButton = qs("[data-camera-retake]");
    if (retakeButton) retakeButton.disabled = true;
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = true;
  }

  function showPreview(dataUrl, meta) {
    const preview = qs("#output-image");
    const panel = qs("[data-preview-panel]");
    if (!preview || !panel) return;

    const probe = new Image();
    probe.onload = () => {
      preview.src = dataUrl;
      panel.classList.remove("d-none");
      setPreviewMeta({
        ...meta,
        resolution: `${probe.naturalWidth} x ${probe.naturalHeight}`,
      });

      if (probe.naturalWidth < 224 || probe.naturalHeight < 224) {
        setMessage("Please upload only a clear plant or leaf image.");
        setPreviewStatus("Image may be too small", "warning");
      } else {
        setSuccess("Image ready for analysis.");
        setPreviewStatus("Ready for analysis", "success");
      }

      sessionSet(pendingImageKey, dataUrl);
      setSubmitEnabled(true);
    };
    probe.onerror = () => {
      setMessage("Please upload only a clear plant or leaf image.");
      clearPreview();
    };
    probe.src = dataUrl;
  }

  function clearCapturedData() {
    const hidden = qs("#captured-image-data");
    if (hidden) hidden.value = "";
    sessionRemove(pendingImageKey);
  }

  function clearUploadInput() {
    const input = qs("[data-image-input]");
    if (input) input.value = "";
  }

  function resetDiseaseImageState() {
    clearNotifications();
    clearPreview();
    clearCapturedData();
  }

  function stopCamera() {
    if (cameraState.stream) {
      cameraState.stream.getTracks().forEach((track) => track.stop());
      cameraState.stream = null;
    }

    const video = qs("#camera-preview");
    if (video) video.srcObject = null;
    setCameraStatus("Camera is closed.");

    qsa("[data-camera-capture], [data-camera-switch], [data-camera-close]").forEach((button) => {
      button.disabled = true;
    });
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = true;
    const openButton = qs("[data-camera-open]");
    if (openButton) openButton.disabled = false;
  }

  function isSecureCameraOrigin() {
    return window.isSecureContext;
  }

  async function openCamera() {
    clearNotifications();

    if (!isSecureCameraOrigin()) {
      setMessage("Unable to access your camera. Please upload an image instead.");
      setCameraStatus("Camera is unavailable.");
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMessage("Unable to access your camera. Please upload an image instead.");
      setCameraStatus("Camera is unavailable.");
      return;
    }

    stopCamera();
    const video = qs("#camera-preview");
    if (!video) return;

    try {
      cameraState.stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: cameraState.facingMode },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      video.srcObject = cameraState.stream;
      await video.play();

      qsa("[data-camera-capture], [data-camera-switch], [data-camera-close]").forEach((button) => {
        button.disabled = false;
      });
      const retakeButton = qs("[data-camera-retake]");
      if (retakeButton) retakeButton.disabled = true;
      const useButton = qs("[data-camera-use]");
      if (useButton) useButton.disabled = true;
      const openButton = qs("[data-camera-open]");
      if (openButton) openButton.disabled = true;
      setCameraStatus("Camera is live. Capture a clear close-up image of a single leaf.");
      setSuccess("Camera is ready. Point it at a clear plant leaf and capture.");
    } catch (error) {
      stopCamera();
      setMessage("Camera permission was denied or the camera is unavailable. Please upload an image instead.");
      setCameraStatus("Camera permission was denied or the camera is unavailable.");
    }
  }

  function captureCameraFrame() {
    const video = qs("#camera-preview");
    const canvas = qs("#camera-canvas");
    const hidden = qs("#captured-image-data");
    if (!video || !canvas || !hidden || !video.videoWidth || !video.videoHeight) {
      setMessage("Camera is not ready yet. Please try again.");
      return;
    }

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      setMessage("Camera image could not be captured. Please try again.");
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    const dataUrl = canvas.toDataURL("image/jpeg", 0.92);
    hidden.value = dataUrl;
    clearUploadInput();
    stopCamera();

    const timestamp = new Date().toLocaleString();
    sessionSet(pendingImageKey, dataUrl);
    showPreview(dataUrl, {
      source: "Camera capture",
      name: `camera-capture-${Date.now()}.jpg`,
      timestamp,
    });
    const retakeButton = qs("[data-camera-retake]");
    if (retakeButton) retakeButton.disabled = false;
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = false;
  }

  async function switchCamera() {
    cameraState.facingMode = cameraState.facingMode === "environment" ? "user" : "environment";
    const select = qs("[data-camera-facing]");
    if (select) select.value = cameraState.facingMode;
    await openCamera();
  }

  function setInputMethod(method) {
    qsa("[data-method-card]").forEach((card) => {
      card.classList.toggle("active", card.dataset.methodCard === method);
    });
    qsa("[data-input-panel]").forEach((panel) => {
      panel.classList.toggle("d-none", panel.dataset.inputPanel !== method);
    });

    resetDiseaseImageState();
    if (method === "upload") {
      stopCamera();
    } else {
      clearUploadInput();
    }
  }

  function readHistory() {
    try {
      const parsed = JSON.parse(storageGet(historyStorageKey) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
      return [];
    }
  }

  function writeHistory(records) {
    storageSet(historyStorageKey, JSON.stringify(records.slice(0, historyLimit)));
  }

  function clearPredictionHistory() {
    storageRemove(historyStorageKey);
    legacyHistoryStorageKeys.forEach((key) => storageRemove(key));
    sessionRemove(pendingImageKey);
    const detail = qs("[data-history-detail]");
    if (detail) {
      detail.classList.add("d-none");
      detail.textContent = "";
    }
    renderPredictionHistory("History cleared.");
  }

  function recordSignature(record) {
    return [record.type, record.crop, record.title, record.message].join("|");
  }

  function savePredictionRecord() {
    const source = qs("#prediction-history-record");
    if (!source) return;

    let record;
    try {
      record = JSON.parse(source.textContent);
    } catch (error) {
      return;
    }

    const now = new Date();
    const pendingImage = record.type === "Disease" ? sessionGet(pendingImageKey) : null;
    const nextRecord = {
      ...record,
      id: window.crypto && window.crypto.randomUUID
        ? window.crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      createdAt: now.toISOString(),
      thumbnail: pendingImage || "",
    };

    const records = readHistory();
    const latest = records[0];
    if (latest && recordSignature(latest) === recordSignature(nextRecord)) {
      const latestTime = new Date(latest.createdAt).getTime();
      if (Number.isFinite(latestTime) && now.getTime() - latestTime < 10000) {
        sessionRemove(pendingImageKey);
        return;
      }
    }

    writeHistory([nextRecord, ...records]);
    sessionRemove(pendingImageKey);
  }

  function renderPredictionHistory(statusMessage = "") {
    const list = qs("[data-prediction-history-list]");
    const countNode = qs("[data-history-count]");
    const statusNode = qs("[data-history-status]");
    const clearButtons = qsa("[data-clear-history]");
    if (!list && !countNode) return;

    const records = readHistory();
    if (countNode) countNode.textContent = String(records.length);
    clearButtons.forEach((button) => {
      button.disabled = records.length === 0;
      button.classList.toggle("disabled", records.length === 0);
      button.setAttribute(
        "aria-label",
        records.length === 0 ? "Prediction history is already clear" : "Clear prediction history"
      );
    });
    if (statusNode) {
      statusNode.textContent = statusMessage
        || (records.length
          ? `${records.length} prediction${records.length === 1 ? "" : "s"} saved only in this browser.`
          : "No saved prediction history in this browser.");
    }
    if (!list) return;

    list.textContent = "";
    if (!records.length) {
      const empty = document.createElement("div");
      empty.className = "history-empty";
      const strong = document.createElement("strong");
      strong.textContent = "No predictions yet.";
      const span = document.createElement("span");
      span.textContent = "Your crop, fertilizer, and disease results will appear here after you run a check.";
      empty.append(strong, span);
      list.append(empty);
      return;
    }

    records.slice(0, 6).forEach((record) => {
      const card = document.createElement("article");
      card.className = "history-card";

      const thumb = document.createElement("div");
      thumb.className = "history-thumb";
      if (record.thumbnail) {
        const image = document.createElement("img");
        image.src = record.thumbnail;
        image.alt = `${record.crop || record.type} prediction thumbnail`;
        image.loading = "lazy";
        thumb.append(image);
      } else {
        thumb.textContent = (record.type || "H").slice(0, 1);
      }

      const title = document.createElement("h3");
      title.textContent = record.title || `${record.type} prediction`;

      const meta = document.createElement("p");
      const confidence = Number(record.confidence);
      const confidenceText = Number.isFinite(confidence) && confidence > 0 ? ` - ${confidence.toFixed(2)}%` : "";
      meta.textContent = `${record.crop || "Unknown crop"}${confidenceText}`;

      const date = document.createElement("time");
      date.dateTime = record.createdAt || "";
      date.textContent = record.createdAt ? new Date(record.createdAt).toLocaleString() : "Recent";

      const actions = document.createElement("div");
      actions.className = "history-actions";

      const view = document.createElement("button");
      view.className = "btn btn-outline-primary btn-sm";
      view.type = "button";
      view.textContent = "View";
      view.dataset.historyView = record.id;

      const download = document.createElement("button");
      download.className = "btn btn-outline-secondary btn-sm";
      download.type = "button";
      download.textContent = "Download";
      download.dataset.historyDownload = record.id;

      const remove = document.createElement("button");
      remove.className = "btn btn-outline-danger btn-sm";
      remove.type = "button";
      remove.textContent = "Delete";
      remove.dataset.historyDelete = record.id;

      actions.append(view, download, remove);
      card.append(thumb, title, meta, date, actions);
      list.append(card);
    });
  }

  function normalizeLocationText(value) {
    return String(value || "")
      .trim()
      .toLowerCase()
      .replace(/&/g, "and")
      .replace(/[^a-z0-9]+/g, " ");
  }

  function showLocationMessage(picker, message, tone = "danger") {
    const messageNode = qs("[data-location-message]", picker);
    if (!messageNode) return;
    messageNode.textContent = message;
    messageNode.dataset.tone = tone;
    messageNode.classList.toggle("d-none", !message);
  }

  function setLocationBadge(picker, state) {
    const badge = qs("[data-location-badge]", picker);
    if (!badge) return;
    badge.textContent = state ? state : "";
    badge.classList.toggle("d-none", !state);
  }

  function makeLocationOption(label, onSelect) {
    const option = document.createElement("button");
    option.className = "searchable-option";
    option.type = "button";
    option.role = "option";
    option.textContent = label;
    option.addEventListener("mousedown", (event) => event.preventDefault());
    option.addEventListener("click", () => onSelect(label));
    return option;
  }

  function parseLocationDataset(picker) {
    try {
      const parsed = JSON.parse(picker.dataset.locations || "{}");
      return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
    } catch (error) {
      return {};
    }
  }

  function initializeLocationPicker() {
    const lastStateKey = "harvestify-last-state";

    qsa("[data-location-picker]").forEach((picker) => {
      const locations = parseLocationDataset(picker);
      const states = Object.keys(locations);
      const stateInput = qs("[data-state-search]", picker);
      const cityInput = qs("[data-city-search]", picker);
      const stateValue = qs("[data-state-value]", picker);
      const cityValue = qs("[data-city-value]", picker);
      const stateOptions = qs("[data-state-options]", picker);
      const cityOptions = qs("[data-city-options]", picker);
      const locationButton = qs("[data-use-location]", picker);

      if (!stateInput || !cityInput || !stateValue || !cityValue || !stateOptions || !cityOptions) return;
      if (!states.length) {
        stateInput.disabled = true;
        cityInput.disabled = true;
        if (locationButton) locationButton.disabled = true;
        const debugMode = picker.dataset.debugMode === "true";
        showLocationMessage(
          picker,
          debugMode
            ? "Developer mode: location data was not provided to the page."
            : "Location options are temporarily unavailable. Please refresh the page."
        );
        return;
      }

      function closeOptions() {
        qsa(".searchable-select", picker).forEach((select) => select.classList.remove("open"));
        stateInput.setAttribute("aria-expanded", "false");
        cityInput.setAttribute("aria-expanded", "false");
      }

      function openOptions(input, optionsBox) {
        closeOptions();
        const select = input.closest(".searchable-select");
        if (select) select.classList.add("open");
        input.setAttribute("aria-expanded", "true");
        optionsBox.scrollTop = 0;
      }

      function renderOptions(optionsBox, values, query, onSelect) {
        optionsBox.textContent = "";
        const normalizedQuery = normalizeLocationText(query);
        const matches = values
          .filter((value) => normalizeLocationText(value).includes(normalizedQuery))
          .slice(0, 80);

        if (!matches.length) {
          const empty = document.createElement("div");
          empty.className = "searchable-empty";
          empty.textContent = "No matching location found";
          optionsBox.append(empty);
          return;
        }

        matches.forEach((value) => {
          optionsBox.append(makeLocationOption(value, onSelect));
        });
      }

      function resetCity() {
        cityInput.value = "";
        cityValue.value = "";
        cityInput.disabled = !stateValue.value;
        cityOptions.textContent = "";
      }

      function selectState(state) {
        stateInput.value = state;
        stateValue.value = state;
        storageSet(lastStateKey, state);
        setLocationBadge(picker, state);
        resetCity();
        cityInput.placeholder = "Select Agricultural City";
        showLocationMessage(picker, "");
        closeOptions();
      }

      function selectCity(city) {
        cityInput.value = city;
        cityValue.value = city;
        showLocationMessage(picker, "");
        closeOptions();
      }

      function renderStates(query = "") {
        renderOptions(stateOptions, states, query, selectState);
      }

      function renderCities(query = "") {
        const selectedState = stateValue.value;
        const cities = selectedState && locations[selectedState] ? locations[selectedState] : [];
        renderOptions(cityOptions, cities, query, selectCity);
      }

      function validateExactSelection() {
        const state = states.find((candidate) => candidate === stateValue.value);
        const cityList = state ? locations[state] || [] : [];
        const city = cityList.find((candidate) => candidate === cityValue.value);
        if (!state) {
          showLocationMessage(picker, "Please select your State.");
          stateInput.focus();
          return false;
        }
        if (!city) {
          showLocationMessage(picker, "Please select an Agricultural City.");
          cityInput.focus();
          return false;
        }
        showLocationMessage(picker, "");
        return true;
      }

      renderStates();
      const rememberedState = storageGet(lastStateKey);
      if (rememberedState && states.includes(rememberedState)) {
        selectState(rememberedState);
      }

      stateInput.addEventListener("focus", () => {
        renderStates(stateInput.value);
        openOptions(stateInput, stateOptions);
      });
      stateInput.addEventListener("input", () => {
        stateValue.value = "";
        setLocationBadge(picker, "");
        resetCity();
        renderStates(stateInput.value);
        openOptions(stateInput, stateOptions);
      });
      stateInput.addEventListener("keydown", (event) => {
        const firstOption = qs(".searchable-option", stateOptions);
        if (event.key === "Enter" && firstOption) {
          event.preventDefault();
          firstOption.click();
        }
      });

      cityInput.addEventListener("focus", () => {
        if (!stateValue.value) {
          showLocationMessage(picker, "Please select your State first.");
          stateInput.focus();
          return;
        }
        renderCities(cityInput.value);
        openOptions(cityInput, cityOptions);
      });
      cityInput.addEventListener("input", () => {
        cityValue.value = "";
        renderCities(cityInput.value);
        openOptions(cityInput, cityOptions);
      });
      cityInput.addEventListener("keydown", (event) => {
        const firstOption = qs(".searchable-option", cityOptions);
        if (event.key === "Enter" && firstOption) {
          event.preventDefault();
          firstOption.click();
        }
      });

      picker.addEventListener("focusout", () => {
        setTimeout(() => {
          if (!picker.contains(document.activeElement)) closeOptions();
        }, 120);
      });

      if (locationButton) {
        locationButton.addEventListener("click", () => {
          if (!navigator.geolocation) {
            showLocationMessage(picker, "Unable to detect your location. Please select it manually.");
            return;
          }

          locationButton.disabled = true;
          showLocationMessage(picker, "Detecting your location...", "info");
          navigator.geolocation.getCurrentPosition(
            async (position) => {
              try {
                const { latitude, longitude } = position.coords;
                const response = await fetch(
                  `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(latitude)}&lon=${encodeURIComponent(longitude)}`
                );
                if (!response.ok) throw new Error("Reverse geocoding failed");
                const payload = await response.json();
                const address = payload.address || {};
                const detectedState = address.state || address.region || "";
                const state = states.find(
                  (candidate) => normalizeLocationText(candidate) === normalizeLocationText(detectedState)
                );
                if (!state) {
                  showLocationMessage(picker, "Could not match your current state. Please select it manually.");
                  return;
                }

                selectState(state);
                const cityCandidates = [
                  address.city,
                  address.town,
                  address.village,
                  address.municipality,
                  address.county,
                  address.state_district,
                ].filter(Boolean);
                const cities = locations[state] || [];
                const city = cities.find((candidate) => {
                  const normalizedCandidate = normalizeLocationText(candidate);
                  return cityCandidates.some((detected) => {
                    const normalizedDetected = normalizeLocationText(detected);
                    return normalizedCandidate === normalizedDetected
                      || normalizedCandidate.includes(normalizedDetected)
                      || normalizedDetected.includes(normalizedCandidate);
                  });
                });

                if (city) {
                  selectCity(city);
                  showLocationMessage(picker, "Location filled from your browser position.", "success");
                } else {
                  showLocationMessage(picker, "State detected. Please choose the nearest agricultural city.");
                  cityInput.focus();
                }
              } catch (error) {
                showLocationMessage(picker, "Could not detect location automatically. Please select it manually.");
              } finally {
                locationButton.disabled = false;
              }
            },
            () => {
              locationButton.disabled = false;
              showLocationMessage(picker, "Location permission was denied. Please select State and City manually.");
            },
            { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 }
          );
        });
      }

      picker.validateLocation = validateExactSelection;
    });
  }

  function validateLocationPickers(form) {
    const pickers = qsa("[data-location-picker]", form);
    return pickers.every((picker) => {
      if (typeof picker.validateLocation === "function") {
        return picker.validateLocation();
      }
      return true;
    });
  }

  function showHistoryDetail(record) {
    const detail = qs("[data-history-detail]");
    if (!detail) return;
    detail.classList.remove("d-none");
    detail.textContent = "";

    const title = document.createElement("h3");
    title.className = "section-heading";
    title.textContent = record.title || `${record.type} prediction`;

    const summary = document.createElement("p");
    summary.className = "text-secondary";
    summary.textContent = record.message || `${record.type} result for ${record.crop || "unknown crop"}.`;

    const pre = document.createElement("pre");
    pre.className = "history-json";
    pre.textContent = JSON.stringify(record, null, 2);

    detail.append(title, summary, pre);
    detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function downloadHistoryRecord(record) {
    const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `harvestify-${record.type || "prediction"}-${record.id}.json`.toLowerCase();
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function initializePredictionHistory() {
    savePredictionRecord();
    renderPredictionHistory();

    qsa("[data-clear-history]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        clearPredictionHistory();
      });
    });

    document.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;

      const clearButton = target.closest("[data-clear-history]");
      if (clearButton) {
        event.preventDefault();
        clearPredictionHistory();
        return;
      }

      const viewButton = target.closest("[data-history-view]");
      const downloadButton = target.closest("[data-history-download]");
      const deleteButton = target.closest("[data-history-delete]");
      if (!viewButton && !downloadButton && !deleteButton) return;

      const id = (viewButton || downloadButton || deleteButton).dataset.historyView
        || (viewButton || downloadButton || deleteButton).dataset.historyDownload
        || (viewButton || downloadButton || deleteButton).dataset.historyDelete;
      const records = readHistory();
      const record = records.find((item) => item.id === id);
      if (!record) return;

      if (viewButton) showHistoryDetail(record);
      if (downloadButton) downloadHistoryRecord(record);
      if (deleteButton) {
        writeHistory(records.filter((item) => item.id !== id));
        renderPredictionHistory();
      }
    });
  }

  function initializeRipples() {
    document.addEventListener("click", (event) => {
      const button = event.target instanceof Element ? event.target.closest(".btn, [data-ripple]") : null;
      if (!button || button.disabled) return;

      const rect = button.getBoundingClientRect();
      const ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.left = `${event.clientX - rect.left}px`;
      ripple.style.top = `${event.clientY - rect.top}px`;
      button.append(ripple);
      setTimeout(() => ripple.remove(), 560);
    });
  }

  function startProgress(form) {
    document.body.classList.add("is-loading");
    const button = form.querySelector('button[type="submit"]');
    const spinner = button ? button.querySelector(".spinner-border") : null;
    if (button) button.setAttribute("disabled", "disabled");
    if (spinner) spinner.classList.remove("d-none");

    const progress = qs("[data-analysis-progress]", form);
    const bar = qs("[data-progress-bar]", form);
    if (!progress || !bar) return;

    progress.classList.remove("d-none");
    const stages = [
      { selector: '[data-progress-step="1"]', width: "34%", delay: 0 },
      { selector: '[data-progress-step="2"]', width: "68%", delay: 500 },
      { selector: '[data-progress-step="3"]', width: "96%", delay: 1000 },
    ];

    stages.forEach((stage) => {
      setTimeout(() => {
        const step = qs(stage.selector, form);
        if (step) step.classList.add("active");
        bar.style.width = stage.width;
      }, stage.delay);
    });
  }

  qsa("[data-loading-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!validateLocationPickers(form)) {
        event.preventDefault();
        return;
      }

      if (form.matches("[data-disease-form]")) {
        const hidden = qs("#captured-image-data");
        const input = qs("[data-image-input]");
        const hasUpload = input && input.files && input.files.length > 0;
        const hasCapture = hidden && hidden.value;
        if (!hasUpload && !hasCapture) {
          event.preventDefault();
          setMessage("Please upload or capture a clear plant or leaf image first.");
          return;
        }
        setSuccess("Analyzing image...");
      }
      startProgress(form);
    });
  });

  qsa("[data-image-input]").forEach((input) => {
    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      handleSelectedFile(file, input);
    });
  });

  function handleSelectedFile(file, input) {
    clearNotifications();
    clearPreview();
    clearCapturedData();

    if (!file) return;

    if (!allowedTypes.has(file.type)) {
      setMessage("Unsupported file type. Please upload JPG, JPEG, PNG, or WEBP.");
      if (input) input.value = "";
      updateFileDetails(null);
      return;
    }

    if (file.size > maxUploadBytes()) {
      setMessage(`File is too large. Maximum size is ${formatBytes(maxUploadBytes())}.`);
      if (input) input.value = "";
      updateFileDetails(null);
      return;
    }

    updateFileDetails(file);
    const reader = new FileReader();
    reader.onload = () => {
      showPreview(reader.result, {
        source: "Uploaded image",
        name: file.name,
        timestamp: "-",
      });
    };
    reader.onerror = () => {
      setMessage("Image could not be read. Please upload a different file.");
    };
    reader.readAsDataURL(file);
  }

  qsa("[data-upload-zone]").forEach((zone) => {
    const input = qs("[data-image-input]");
    ["dragenter", "dragover"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.remove("drag-over");
      });
    });
    zone.addEventListener("drop", (event) => {
      const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (!file) return;
      if (input && window.DataTransfer) {
        const dataTransfer = new DataTransfer();
        dataTransfer.items.add(file);
        input.files = dataTransfer.files;
      }
      handleSelectedFile(file, input);
    });
  });

  qsa("[data-input-method]").forEach((radio) => {
    radio.addEventListener("change", () => {
      if (radio.checked) setInputMethod(radio.value);
    });
  });

  const facingSelect = qs("[data-camera-facing]");
  if (facingSelect) {
    facingSelect.addEventListener("change", () => {
      cameraState.facingMode = facingSelect.value;
      if (cameraState.stream) openCamera();
    });
  }

  const openButton = qs("[data-camera-open]");
  if (openButton) openButton.addEventListener("click", openCamera);

  const captureButton = qs("[data-camera-capture]");
  if (captureButton) captureButton.addEventListener("click", captureCameraFrame);

  const switchButton = qs("[data-camera-switch]");
  if (switchButton) switchButton.addEventListener("click", switchCamera);

  const closeButton = qs("[data-camera-close]");
  if (closeButton) closeButton.addEventListener("click", stopCamera);

  const retakeButton = qs("[data-camera-retake]");
  if (retakeButton) {
    retakeButton.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      openCamera();
    });
  }

  const useCaptureButton = qs("[data-camera-use]");
  if (useCaptureButton) {
    useCaptureButton.addEventListener("click", () => {
      const hidden = qs("#captured-image-data");
      if (!hidden || !hidden.value) {
        setMessage("Capture an image before using it.");
        return;
      }
      setSuccess("Captured image selected for analysis.");
      setSubmitEnabled(true);
    });
  }

  const clearImageButton = qs("[data-clear-image]");
  if (clearImageButton) {
    clearImageButton.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      stopCamera();
    });
  }

  qsa("[data-preview-reset]").forEach((button) => {
    button.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      stopCamera();
    });
  });

  initializeTheme();
  initializeRipples();
  initializeLocationPicker();
  initializePredictionHistory();

  window.addEventListener("pagehide", stopCamera);
  window.addEventListener("beforeunload", stopCamera);
})();

```

## app/static/css/app.css

```css
:root {
  color-scheme: light;
  --app-bg: #f8fafc;
  --app-bg-soft: #eef6f0;
  --app-card: #ffffff;
  --app-card-strong: #ffffff;
  --app-card-glass: rgba(255, 255, 255, 0.78);
  --app-primary: #16a34a;
  --app-primary-strong: #15803d;
  --app-secondary: #22c55e;
  --app-accent: #0ea5e9;
  --app-text: #0f172a;
  --app-muted: #64748b;
  --app-border: #e2e8f0;
  --app-border-strong: #cbd5e1;
  --app-nav-bg: rgba(15, 23, 42, 0.92);
  --app-nav-text: #f8fafc;
  --app-footer-bg: #0f172a;
  --app-success: #16a34a;
  --app-warning: #d97706;
  --app-danger: #dc2626;
  --app-info: #0284c7;
  --app-success-soft: #dcfce7;
  --app-warning-soft: #fef3c7;
  --app-danger-soft: #fee2e2;
  --app-info-soft: #e0f2fe;
  --app-shadow: 0 18px 45px rgba(15, 23, 42, 0.08);
  --app-shadow-hover: 0 24px 70px rgba(15, 23, 42, 0.14);
  --app-focus: 0 0 0 0.22rem rgba(34, 197, 94, 0.28);
  --app-radius: 14px;
  --app-radius-sm: 10px;
  --app-transition: 180ms ease;
  --bs-body-bg: var(--app-bg);
  --bs-body-color: var(--app-text);
  --bs-border-color: var(--app-border);
}

html[data-theme="dark"] {
  color-scheme: dark;
  --app-bg: #0f172a;
  --app-bg-soft: #111827;
  --app-card: #1e293b;
  --app-card-strong: #162033;
  --app-card-glass: rgba(30, 41, 59, 0.78);
  --app-primary: #22c55e;
  --app-primary-strong: #4ade80;
  --app-secondary: #4ade80;
  --app-accent: #38bdf8;
  --app-text: #f8fafc;
  --app-muted: #cbd5e1;
  --app-border: #334155;
  --app-border-strong: #475569;
  --app-nav-bg: rgba(2, 6, 23, 0.92);
  --app-nav-text: #f8fafc;
  --app-footer-bg: #020617;
  --app-success: #22c55e;
  --app-warning: #facc15;
  --app-danger: #fb7185;
  --app-info: #38bdf8;
  --app-success-soft: rgba(34, 197, 94, 0.14);
  --app-warning-soft: rgba(250, 204, 21, 0.14);
  --app-danger-soft: rgba(251, 113, 133, 0.14);
  --app-info-soft: rgba(56, 189, 248, 0.14);
  --app-shadow: 0 18px 55px rgba(0, 0, 0, 0.32);
  --app-shadow-hover: 0 28px 80px rgba(0, 0, 0, 0.44);
  --app-focus: 0 0 0 0.22rem rgba(74, 222, 128, 0.30);
}

* {
  box-sizing: border-box;
}

html {
  scroll-behavior: smooth;
}

body {
  min-height: 100vh;
  color: var(--app-text);
  background:
    radial-gradient(circle at 12% 8%, color-mix(in srgb, var(--app-primary) 16%, transparent), transparent 32rem),
    radial-gradient(circle at 88% 20%, color-mix(in srgb, var(--app-accent) 12%, transparent), transparent 34rem),
    var(--app-bg);
  font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  transition: background-color var(--app-transition), color var(--app-transition);
}

a {
  color: var(--app-primary-strong);
  text-underline-offset: 0.2em;
}

a:hover {
  color: var(--app-primary);
}

img,
video {
  max-width: 100%;
}

.skip-link {
  position: fixed;
  left: 1rem;
  top: 1rem;
  z-index: 2000;
  transform: translateY(-150%);
  padding: 0.65rem 1rem;
  color: var(--app-text);
  background: var(--app-card);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  box-shadow: var(--app-shadow);
  transition: transform var(--app-transition);
}

.skip-link:focus {
  transform: translateY(0);
}

.page-shell {
  min-height: calc(100vh - 138px);
  animation: pageFade 240ms ease both;
}

.app-navbar {
  background: var(--app-nav-bg);
  border-bottom: 1px solid color-mix(in srgb, var(--app-border) 34%, transparent);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.18);
  backdrop-filter: blur(18px);
}

.app-navbar .container {
  gap: 0.75rem;
}

.navbar-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
  margin-left: auto;
  order: 3;
}

.navbar-collapse {
  order: 2;
}

.navbar-toggler {
  border-color: rgba(255, 255, 255, 0.24);
  border-radius: var(--app-radius-sm);
}

.navbar-toggler:focus {
  box-shadow: var(--app-focus);
}

.navbar-brand,
.app-navbar .nav-link {
  color: var(--app-nav-text);
}

.app-navbar .nav-link {
  position: relative;
  opacity: 0.76;
  font-weight: 650;
  transition: opacity var(--app-transition), color var(--app-transition);
}

.app-navbar .nav-link:hover,
.app-navbar .nav-link:focus,
.app-navbar .nav-link.active {
  color: var(--app-nav-text);
  opacity: 1;
}

.app-navbar .nav-link::after {
  position: absolute;
  right: 0.5rem;
  bottom: 0.25rem;
  left: 0.5rem;
  height: 2px;
  content: "";
  background: var(--app-secondary);
  border-radius: 999px;
  transform: scaleX(0);
  transform-origin: center;
  transition: transform var(--app-transition);
}

.app-navbar .nav-link:hover::after,
.app-navbar .nav-link:focus::after,
.app-navbar .nav-link.active::after {
  transform: scaleX(1);
}

.brand-logo {
  width: 42px;
  height: 42px;
  object-fit: contain;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.18);
}

.theme-toggle {
  display: inline-flex;
  align-items: center;
  padding: 0;
  border: 0;
  color: var(--app-nav-text);
  background: transparent;
}

.theme-toggle:focus-visible {
  outline: 0;
}

.theme-toggle:focus-visible .theme-toggle-track {
  box-shadow: var(--app-focus);
}

.theme-toggle-track {
  position: relative;
  display: inline-flex;
  align-items: center;
  width: 58px;
  height: 32px;
  padding: 3px;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 999px;
  transition: background var(--app-transition), border-color var(--app-transition);
}

.theme-toggle-thumb {
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  color: #0f172a;
  background: #f8fafc;
  border-radius: 50%;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.24);
  transform: translateX(0);
  transition: transform 220ms ease, color var(--app-transition), background var(--app-transition);
}

html[data-theme="dark"] .theme-toggle-thumb {
  color: #f8fafc;
  background: #22c55e;
  transform: translateX(26px);
}

.theme-icon {
  width: 15px;
  height: 15px;
  fill: currentColor;
  grid-area: 1 / 1;
  transition: opacity var(--app-transition), transform var(--app-transition);
}

.theme-icon-moon,
html[data-theme="dark"] .theme-icon-sun {
  opacity: 0;
  transform: scale(0.72) rotate(-20deg);
}

html[data-theme="dark"] .theme-icon-moon {
  opacity: 1;
  transform: scale(1) rotate(0);
}

.dashboard-band {
  background:
    linear-gradient(90deg, color-mix(in srgb, var(--app-bg) 94%, transparent), color-mix(in srgb, var(--app-bg) 70%, transparent)),
    url("../images/farm_background.jpg") center/cover;
  border-bottom: 1px solid var(--app-border);
}

.tool-band,
.result-band {
  min-height: calc(100vh - 160px);
}

.display-title,
.tool-header h1,
.result-card h1 {
  font-weight: 780;
  letter-spacing: 0;
}

.tool-header,
.result-card,
.feature-card,
.summary-card,
.history-section,
.status-panel {
  animation: cardEnter 280ms ease both;
}

.eyebrow {
  color: var(--app-accent);
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.02em;
  text-transform: uppercase;
}

.text-secondary,
.text-muted,
.small.text-secondary {
  color: var(--app-muted) !important;
}

.status-panel,
.tool-card,
.result-card,
.feature-card,
.summary-card,
.history-section {
  background: var(--app-card-glass);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
  box-shadow: var(--app-shadow);
  backdrop-filter: blur(18px);
}

.status-panel {
  padding: 1.25rem;
}

.panel-title,
.section-heading {
  color: var(--app-text);
  font-size: 1.05rem;
  font-weight: 760;
}

.status-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.85rem 0;
  border-bottom: 1px solid var(--app-border);
}

.status-row:last-of-type {
  border-bottom: 0;
}

.dashboard-stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem;
}

.summary-card {
  display: grid;
  gap: 0.25rem;
  min-height: 128px;
  padding: 1.1rem;
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.summary-card:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--app-primary) 42%, var(--app-border));
  box-shadow: var(--app-shadow-hover);
}

.summary-card span,
.summary-card small {
  color: var(--app-muted);
}

.summary-card strong {
  color: var(--app-text);
  font-size: clamp(1.4rem, 3vw, 2rem);
  line-height: 1.1;
}

.feature-card {
  position: relative;
  overflow: hidden;
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.feature-card:hover {
  transform: translateY(-4px);
  border-color: color-mix(in srgb, var(--app-primary) 42%, var(--app-border));
  box-shadow: var(--app-shadow-hover);
}

.feature-card h2 {
  color: var(--app-text);
  font-size: 1.1rem;
  font-weight: 740;
}

.feature-card p {
  color: var(--app-muted);
}

.feature-img {
  width: 100%;
  height: 170px;
  object-fit: cover;
}

.tool-header {
  margin-bottom: 1.5rem;
}

.tool-header p {
  color: var(--app-muted);
}

.tool-card,
.result-card {
  padding: clamp(1.2rem, 3vw, 2rem);
}

.prediction-result-card {
  position: relative;
  overflow: hidden;
}

.prediction-result-card::before {
  position: absolute;
  inset: 0 0 auto;
  height: 4px;
  content: "";
  background: linear-gradient(90deg, var(--app-primary), var(--app-accent));
}

.form-label {
  color: var(--app-text);
  font-weight: 700;
}

.form-control,
.form-select {
  color: var(--app-text);
  background-color: var(--app-card-strong);
  border-color: var(--app-border);
  border-radius: var(--app-radius-sm);
  min-height: 46px;
  transition: border-color var(--app-transition), box-shadow var(--app-transition), background-color var(--app-transition);
}

.form-control:focus,
.form-select:focus {
  color: var(--app-text);
  background-color: var(--app-card-strong);
  border-color: var(--app-primary);
  box-shadow: var(--app-focus);
}

.form-control::placeholder {
  color: var(--app-muted);
}

.form-text {
  color: var(--app-muted);
}

.location-picker {
  display: grid;
  gap: 1rem;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.location-picker-header,
.location-picker-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.location-picker-header h2 {
  margin: 0;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 780;
}

.location-picker-header p {
  margin: 0.25rem 0 0;
  color: var(--app-muted);
}

.location-picker-actions {
  flex-wrap: wrap;
  justify-content: flex-end;
}

.location-badge {
  display: inline-flex;
  align-items: center;
  min-height: 2rem;
  padding: 0.3rem 0.7rem;
  color: var(--app-primary-strong);
  background: var(--app-success-soft);
  border: 1px solid color-mix(in srgb, var(--app-primary) 28%, var(--app-border));
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 800;
}

.searchable-select {
  position: relative;
}

.searchable-input {
  padding-left: 2.75rem;
}

.searchable-input:disabled {
  cursor: not-allowed;
  opacity: 0.68;
}

.field-icon {
  position: absolute;
  top: 50%;
  left: 0.9rem;
  z-index: 2;
  display: inline-grid;
  place-items: center;
  width: 1.15rem;
  height: 1.15rem;
  color: var(--app-primary);
  pointer-events: none;
  transform: translateY(-50%);
}

.field-icon svg {
  width: 100%;
  height: 100%;
  fill: currentColor;
}

.searchable-options {
  position: absolute;
  right: 0;
  left: 0;
  top: calc(100% + 0.35rem);
  z-index: 30;
  display: none;
  max-height: 260px;
  padding: 0.35rem;
  overflow-y: auto;
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  box-shadow: var(--app-shadow-hover);
}

.searchable-select.open .searchable-options {
  display: grid;
  gap: 0.2rem;
  animation: dropdownEnter 140ms ease both;
}

.searchable-option {
  width: 100%;
  padding: 0.65rem 0.75rem;
  color: var(--app-text);
  text-align: left;
  background: transparent;
  border: 0;
  border-radius: 8px;
  transition: background-color var(--app-transition), color var(--app-transition);
}

.searchable-option:hover,
.searchable-option:focus {
  color: var(--app-primary-strong);
  background: color-mix(in srgb, var(--app-primary) 12%, transparent);
  outline: 0;
}

.searchable-empty {
  padding: 0.75rem;
  color: var(--app-muted);
  font-size: 0.9rem;
}

.location-message {
  padding: 0.75rem 0.9rem;
  color: var(--app-danger);
  background: var(--app-danger-soft);
  border: 1px solid color-mix(in srgb, var(--app-danger) 30%, var(--app-border));
  border-radius: var(--app-radius-sm);
  font-weight: 700;
}

.location-message[data-tone="info"] {
  color: var(--app-info);
  background: var(--app-info-soft);
  border-color: color-mix(in srgb, var(--app-info) 30%, var(--app-border));
}

.location-message[data-tone="success"] {
  color: var(--app-success);
  background: var(--app-success-soft);
  border-color: color-mix(in srgb, var(--app-success) 30%, var(--app-border));
}

.weather-status-card {
  border-left: 5px solid var(--app-primary);
}

.form-check-input {
  background-color: var(--app-card-strong);
  border-color: var(--app-border-strong);
}

.form-check-input:checked {
  background-color: var(--app-primary);
  border-color: var(--app-primary);
}

.form-check-input:focus {
  box-shadow: var(--app-focus);
}

.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin-top: 1.5rem;
}

.btn {
  position: relative;
  overflow: hidden;
  border-radius: var(--app-radius-sm);
  font-weight: 750;
  transition: transform var(--app-transition), box-shadow var(--app-transition), background-color var(--app-transition), border-color var(--app-transition), color var(--app-transition);
}

.btn:hover {
  transform: translateY(-1px);
}

.btn:focus-visible {
  box-shadow: var(--app-focus);
}

.btn:disabled,
.btn.disabled {
  transform: none;
  cursor: not-allowed;
  opacity: 0.6;
}

.btn-primary {
  --bs-btn-bg: var(--app-primary);
  --bs-btn-border-color: var(--app-primary);
  --bs-btn-hover-bg: var(--app-primary-strong);
  --bs-btn-hover-border-color: var(--app-primary-strong);
  --bs-btn-active-bg: var(--app-primary-strong);
  --bs-btn-active-border-color: var(--app-primary-strong);
  --bs-btn-disabled-bg: var(--app-primary);
  --bs-btn-disabled-border-color: var(--app-primary);
  box-shadow: 0 10px 24px color-mix(in srgb, var(--app-primary) 22%, transparent);
}

.btn-outline-primary {
  --bs-btn-color: var(--app-primary-strong);
  --bs-btn-border-color: var(--app-primary);
  --bs-btn-hover-bg: var(--app-primary);
  --bs-btn-hover-border-color: var(--app-primary);
  --bs-btn-hover-color: #ffffff;
}

.btn-outline-secondary,
.btn-outline-danger {
  background: color-mix(in srgb, var(--app-card) 65%, transparent);
}

.ripple {
  position: absolute;
  width: 12px;
  height: 12px;
  pointer-events: none;
  background: rgba(255, 255, 255, 0.45);
  border-radius: 50%;
  transform: translate(-50%, -50%) scale(0);
  animation: ripple 520ms ease-out;
}

.upload-zone {
  display: grid;
  gap: 1rem;
}

.upload-dropzone {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 188px;
  padding: 1rem;
  border: 2px dashed var(--app-border-strong);
  border-radius: var(--app-radius);
  background: color-mix(in srgb, var(--app-card) 78%, var(--app-primary) 6%);
  cursor: pointer;
  transition: border-color var(--app-transition), background var(--app-transition), box-shadow var(--app-transition), transform var(--app-transition);
}

.upload-dropzone:hover,
.upload-dropzone.drag-over {
  border-color: var(--app-primary);
  background: color-mix(in srgb, var(--app-card) 70%, var(--app-primary) 12%);
  box-shadow: var(--app-focus);
  transform: translateY(-2px);
}

.upload-dropzone-input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.upload-dropzone-content {
  display: grid;
  justify-items: center;
  gap: 0.4rem;
  text-align: center;
  pointer-events: none;
}

.upload-dropzone-content span {
  color: var(--app-muted);
}

.upload-icon,
.method-icon {
  display: inline-grid;
  place-items: center;
}

.upload-icon {
  width: 54px;
  height: 54px;
  color: var(--app-primary);
  background: var(--app-success-soft);
  border-radius: 50%;
}

.upload-icon svg,
.method-icon svg {
  width: 1.35rem;
  height: 1.35rem;
  fill: currentColor;
}

.file-detail-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: 0.75rem;
  padding: 0.75rem 1rem;
  color: var(--app-muted);
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  font-size: 0.9rem;
}

.disease-capture-card {
  display: grid;
  gap: 1.5rem;
}

.input-method-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.input-method-card {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: center;
  gap: 0.85rem;
  min-height: 104px;
  padding: 1rem;
  color: var(--app-text);
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
  cursor: pointer;
  transition: border-color var(--app-transition), box-shadow var(--app-transition), background var(--app-transition), transform var(--app-transition);
}

.input-method-card:hover,
.input-method-card.active {
  border-color: var(--app-primary);
  background: color-mix(in srgb, var(--app-card) 74%, var(--app-primary) 10%);
  box-shadow: var(--app-focus);
  transform: translateY(-2px);
}

.input-method-card small {
  display: block;
  color: var(--app-muted);
  margin-top: 0.15rem;
}

.method-icon {
  width: 46px;
  height: 46px;
  color: var(--app-primary);
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: 12px;
}

.camera-toolbar {
  display: grid;
  grid-template-columns: minmax(180px, 240px) 1fr;
  gap: 1rem;
  align-items: end;
}

.camera-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
}

.camera-stage {
  position: relative;
  display: grid;
  min-height: 260px;
  overflow: hidden;
  background: #020617;
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.camera-preview {
  width: 100%;
  max-height: 520px;
  aspect-ratio: 16 / 9;
  object-fit: contain;
  background: #020617;
}

.camera-status {
  position: absolute;
  right: 1rem;
  bottom: 1rem;
  left: 1rem;
  padding: 0.55rem 0.8rem;
  color: #f8fafc;
  background: rgba(2, 6, 23, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 999px;
  font-size: 0.85rem;
  backdrop-filter: blur(12px);
}

.preview-panel,
.analysis-progress {
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.preview-panel {
  padding: 1rem;
}

.preview-grid {
  display: grid;
  grid-template-columns: minmax(220px, 0.9fr) 1fr;
  gap: 1rem;
  align-items: start;
}

.image-preview {
  width: 100%;
  max-height: 380px;
  object-fit: contain;
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  padding: 0.5rem;
}

.gradcam-panel {
  display: grid;
  grid-template-columns: 1fr minmax(220px, 360px);
  gap: 1rem;
  align-items: center;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.gradcam-image {
  width: 100%;
  aspect-ratio: 1 / 1;
  object-fit: cover;
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
}

.preview-details dl {
  display: grid;
  gap: 0.8rem;
  margin: 0;
}

.preview-details dl div {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 0.75rem;
  padding-bottom: 0.7rem;
  border-bottom: 1px solid var(--app-border);
}

.preview-details dt {
  color: var(--app-muted);
  font-weight: 740;
}

.preview-details dd {
  margin: 0;
  word-break: break-word;
}

.validation-pill,
.confidence-badge,
.confidence-chip {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  min-height: 1.75rem;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 800;
}

.validation-pill {
  color: var(--app-info);
  background: var(--app-info-soft);
}

.validation-pill[data-tone="success"] {
  color: var(--app-success);
  background: var(--app-success-soft);
}

.validation-pill[data-tone="warning"] {
  color: var(--app-warning);
  background: var(--app-warning-soft);
}

.confidence-high {
  color: var(--app-success);
  background: var(--app-success-soft);
}

.confidence-medium {
  color: var(--app-warning);
  background: var(--app-warning-soft);
}

.confidence-low {
  color: var(--app-danger);
  background: var(--app-danger-soft);
}

.analysis-progress {
  padding: 1rem;
}

.progress,
.analysis-progress .progress {
  height: 0.72rem;
  background: color-mix(in srgb, var(--app-border) 76%, transparent);
  border-radius: 999px;
}

.progress-bar,
.analysis-progress .progress-bar {
  background: linear-gradient(90deg, var(--app-primary), var(--app-secondary));
  transition: width 300ms ease;
}

.analysis-progress ol {
  display: grid;
  gap: 0.45rem;
  margin: 0;
  padding-left: 1.2rem;
  color: var(--app-muted);
}

.analysis-progress li.active {
  color: var(--app-primary-strong);
  font-weight: 750;
}

body.is-loading .tool-card {
  position: relative;
}

body.is-loading .tool-card::after {
  position: absolute;
  inset: auto 1.25rem 1.25rem;
  height: 0.75rem;
  content: "";
  background: linear-gradient(90deg, transparent, color-mix(in srgb, var(--app-primary) 28%, transparent), transparent);
  border-radius: 999px;
  animation: shimmer 1.2s linear infinite;
}

.metric-box {
  display: grid;
  gap: 0.25rem;
  min-height: 86px;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
}

.metric-box span {
  color: var(--app-muted);
  font-size: 0.84rem;
}

.metric-box strong {
  color: var(--app-text);
  font-size: 1.2rem;
}

.nutrient-analysis-list,
.recommendation-sections,
.top-prediction-list {
  display: grid;
  gap: 0.9rem;
}

.nutrient-analysis-card,
.recommendation-section,
.top-prediction-row {
  display: grid;
  gap: 0.9rem;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 4%);
  border: 1px solid var(--app-border);
  border-left-width: 5px;
  border-radius: var(--app-radius);
}

.top-prediction-row {
  grid-template-columns: 1fr minmax(170px, 0.34fr);
  align-items: center;
  border-left-color: var(--app-primary);
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.top-prediction-row:hover {
  transform: translateY(-2px);
  box-shadow: var(--app-shadow);
}

.top-prediction-row span {
  display: block;
  color: var(--app-text);
  font-weight: 750;
}

.top-prediction-row small {
  color: var(--app-muted);
}

.top-prediction-score {
  display: grid;
  justify-items: end;
  gap: 0.4rem;
}

.prediction-meter {
  width: 100%;
  height: 0.55rem;
  overflow: hidden;
  background: color-mix(in srgb, var(--app-border) 80%, transparent);
  border-radius: 999px;
}

.prediction-meter span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--app-primary), var(--app-secondary));
  border-radius: inherit;
}

.nutrient-card-header,
.recommendation-section-header,
.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.nutrient-card-header h2,
.recommendation-section-header h3 {
  margin: 0;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 760;
}

.nutrient-detail-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem;
  margin: 0;
}

.nutrient-detail-grid div {
  min-height: 74px;
  padding: 0.75rem;
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
}

.nutrient-detail-grid dt {
  color: var(--app-muted);
  font-size: 0.78rem;
  font-weight: 740;
}

.nutrient-detail-grid dd {
  margin: 0.15rem 0 0;
  color: var(--app-text);
  font-size: 1.1rem;
  font-weight: 780;
}

.nutrient-analysis-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 4%);
  border: 1px solid var(--app-border);
  border-left-width: 5px;
  border-radius: var(--app-radius);
}

.nutrient-analysis-row h2 {
  margin: 0 0 0.25rem;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 760;
}

.nutrient-analysis-row p,
.recommendation-section p {
  margin: 0;
  color: var(--app-muted);
}

.nutrient-balanced,
.recommendation-balanced {
  border-left-color: var(--app-success);
}

.nutrient-low,
.recommendation-low {
  border-left-color: var(--app-warning);
}

.nutrient-high,
.recommendation-high {
  border-left-color: var(--app-danger);
}

.nutrient-status-summary {
  display: grid;
  justify-items: end;
  gap: 0.35rem;
  min-width: 150px;
}

.nutrient-status-summary small {
  color: var(--app-muted);
  text-align: right;
}

.recommendation-list,
.error-list {
  display: grid;
  gap: 0.65rem;
  padding-left: 1.2rem;
}

.recommendation-list li,
.error-list li {
  padding-left: 0.2rem;
}

.history-section {
  padding: clamp(1.2rem, 3vw, 1.5rem);
}

.history-header {
  margin-bottom: 1rem;
}

.history-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

.history-card,
.history-empty,
.history-detail {
  background: color-mix(in srgb, var(--app-card) 84%, var(--app-primary) 4%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.history-card {
  display: grid;
  gap: 0.75rem;
  padding: 0.9rem;
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.history-card:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--app-primary) 44%, var(--app-border));
  box-shadow: var(--app-shadow);
}

.history-thumb {
  display: grid;
  place-items: center;
  width: 100%;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  color: var(--app-primary);
  background: var(--app-success-soft);
  border-radius: var(--app-radius-sm);
  font-size: 1.8rem;
  font-weight: 800;
}

.history-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.history-card h3 {
  margin: 0;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 760;
}

.history-card p,
.history-card time,
.history-empty span {
  color: var(--app-muted);
  font-size: 0.9rem;
}

.history-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.history-empty {
  grid-column: 1 / -1;
  display: grid;
  gap: 0.25rem;
  padding: 1rem;
}

.history-detail {
  margin-top: 1rem;
  padding: 1rem;
}

.history-json {
  max-height: 260px;
  margin: 0;
  padding: 1rem;
  overflow: auto;
  color: var(--app-text);
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  font-size: 0.85rem;
}

.app-footer {
  color: color-mix(in srgb, var(--app-nav-text) 86%, transparent);
  background: var(--app-footer-bg);
  border-top: 1px solid color-mix(in srgb, var(--app-border) 34%, transparent);
  font-size: 0.9rem;
}

.alert {
  color: var(--app-text);
  border-color: var(--app-border);
  border-radius: var(--app-radius-sm);
}

.alert-info {
  background: var(--app-info-soft);
}

.alert-warning {
  background: var(--app-warning-soft);
}

.alert-success {
  background: var(--app-success-soft);
}

.alert-danger {
  background: var(--app-danger-soft);
}

.badge {
  border-radius: 999px;
}

.text-bg-success {
  color: #ffffff !important;
  background-color: var(--app-success) !important;
}

.text-bg-warning {
  color: #111827 !important;
  background-color: var(--app-warning) !important;
}

.text-bg-danger {
  color: #ffffff !important;
  background-color: var(--app-danger) !important;
}

@keyframes pageFade {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes cardEnter {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes ripple {
  to {
    opacity: 0;
    transform: translate(-50%, -50%) scale(18);
  }
}

@keyframes shimmer {
  from {
    background-position: -180px 0;
  }
  to {
    background-position: 180px 0;
  }
}

@keyframes dropdownEnter {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 991.98px) {
  .navbar-actions {
    order: 2;
  }

  .navbar-collapse {
    order: 4;
    flex-basis: 100%;
  }

  .app-navbar .nav-link::after {
    right: auto;
    left: 0;
    width: 54px;
  }

  .dashboard-stat-grid,
  .history-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767.98px) {
  .input-method-grid,
  .camera-toolbar,
  .preview-grid,
  .gradcam-panel,
  .top-prediction-row {
    grid-template-columns: 1fr;
  }

  .camera-actions .btn,
  .form-actions .btn {
    flex: 1 1 100%;
  }

  .preview-details dl div {
    grid-template-columns: 1fr;
    gap: 0.15rem;
  }

  .nutrient-analysis-row,
  .nutrient-card-header,
  .recommendation-section-header,
  .history-header,
  .location-picker-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .location-picker-actions {
    justify-content: flex-start;
    width: 100%;
  }

  .nutrient-status-summary,
  .top-prediction-score {
    justify-items: start;
    width: 100%;
  }

  .nutrient-status-summary small {
    text-align: left;
  }

  .nutrient-detail-grid {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 575.98px) {
  .feature-img {
    height: 145px;
  }

  .dashboard-stat-grid,
  .history-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 420px) {
  .nutrient-detail-grid {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.001ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.001ms !important;
  }
}

```

## app/tests/test_crop_service.py

```python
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

```

## app/tests/test_disease_service.py

```python
from __future__ import annotations

import unittest

import numpy as np

from config import load_settings
from services.disease_service import (
    calibrate_probabilities,
    confidence_status_for_score,
    crop_confidences_from_probabilities,
    normalize_crop_name,
    top_predictions_from_probabilities,
)


class DiseaseServiceHelperTest(unittest.TestCase):
    def test_temperature_scaling_reduces_overconfidence(self) -> None:
        probabilities = np.array([0.97, 0.02, 0.01])
        calibrated = calibrate_probabilities(probabilities, temperature=1.5)
        self.assertLess(calibrated[0], probabilities[0])
        self.assertAlmostEqual(float(np.sum(calibrated)), 1.0, places=6)

    def test_crop_confidence_groups_class_probabilities(self) -> None:
        class_names = [
            "Apple___Apple_scab",
            "Apple___healthy",
            "Grape___Esca_(Black_Measles)",
        ]
        probabilities = np.array([0.35, 0.25, 0.40])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        self.assertEqual(crops[0]["crop_detected"], "Apple")
        self.assertEqual(crops[0]["confidence"], 60.0)

    def test_top_predictions_can_be_filtered_to_detected_crop(self) -> None:
        class_names = [
            "Apple___Apple_scab",
            "Grape___Esca_(Black_Measles)",
            "Apple___Black_rot",
        ]
        probabilities = np.array([0.20, 0.60, 0.15])
        filtered = top_predictions_from_probabilities(
            probabilities,
            class_names,
            top_k=3,
            crop_filter="Apple",
        )
        self.assertEqual(len(filtered), 2)
        self.assertTrue(all(item["crop_detected"] == "Apple" for item in filtered))
        self.assertTrue(all(item["problem_type"] == "Disease" for item in filtered))
        self.assertEqual(filtered[0]["class_name"], "Apple___Apple_scab")

    def test_pest_and_unknown_classes_are_not_forced_into_crop_diseases(self) -> None:
        class_names = [
            "Pest___Mealybug",
            "Unknown___Unsupported_crop",
            "Tomato___Bacterial_spot",
        ]
        probabilities = np.array([0.70, 0.20, 0.10])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        predictions = top_predictions_from_probabilities(probabilities, class_names, top_k=3)
        self.assertEqual(crops[0]["crop_detected"], "Tomato")
        self.assertEqual(predictions[0]["problem_type"], "Pest")
        self.assertEqual(predictions[0]["diagnosis"], "Mealybug")
        self.assertEqual(predictions[1]["problem_type"], "Unknown")

    def test_confidence_status_thresholds(self) -> None:
        settings = load_settings()
        self.assertEqual(confidence_status_for_score(0.90, settings), "high_confidence")
        self.assertEqual(confidence_status_for_score(0.82, settings), "warning_confidence")
        self.assertEqual(confidence_status_for_score(0.75, settings), "top3_only")
        self.assertEqual(confidence_status_for_score(0.65, settings), "top3_only")
        self.assertEqual(confidence_status_for_score(0.50, settings), "uncertain")

    def test_crop_name_normalization(self) -> None:
        self.assertEqual(normalize_crop_name("Corn_(maize)"), "corn")
        self.assertEqual(normalize_crop_name("Pepper, bell"), "pepper bell")


if __name__ == "__main__":
    unittest.main()

```

## app/tests/test_disease_frontend.py

```python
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

```

## app/requirements-training.txt

```text
Pillow>=11,<13
numpy>=1.26,<3
scikit-learn>=1.7,<2
tensorflow>=2.16,<3
matplotlib>=3.8,<4
seaborn>=0.13,<1
tqdm>=4.66,<5
opencv-python-headless>=4.10,<5
onnx>=1.16,<2
tf2onnx>=1.16,<2

```

## app/.env.example

```text
SECRET_KEY=change-me-to-a-long-random-value
FLASK_DEBUG=false
DEBUG_MODE=false

# Optional live weather integration. Leave blank to use manual weather fields.
OPENWEATHER_API_KEY=
WEATHER_TIMEOUT_SECONDS=6
INDIA_LOCATIONS_PATH=../data/india_locations.json

# Paths are relative to this app directory unless absolute.
CROP_MODEL_PATH=models/RandomForest.pkl
CROP_TRAINING_DATA_PATH=../Data-processed/crop_recommendation.csv
DISEASE_MODEL_PATH=models/plant_disease_model.pth
DISEASE_KERAS_MODEL_PATH=models/best_model.keras
DISEASE_CLASS_INDICES_PATH=models/class_indices.json
DISEASE_PREPROCESSING_CONFIG_PATH=models/preprocessing_config.json
DISEASE_CONFIDENCE_THRESHOLD=0.85
DISEASE_WARNING_CONFIDENCE_THRESHOLD=0.80
DISEASE_TOP3_CONFIDENCE_THRESHOLD=0.60
DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD=0.60
DISEASE_CROP_CONFIDENCE_THRESHOLD=0.55
DISEASE_TEMPERATURE=1.30
FERTILIZER_TARGETS_PATH=Data/crop_npk_targets.json
FERTILIZER_RECOMMENDATIONS_PATH=Data/fertilizer_recommendations.json
FERTILIZER_TOLERANCE_UNITS=10

MAX_UPLOAD_BYTES=5242880
ALLOWED_IMAGE_EXTENSIONS=jpg,jpeg,png,webp

PLANT_CONFIDENCE_THRESHOLD=0.80
MIN_IMAGE_WIDTH=224
MIN_IMAGE_HEIGHT=224
MIN_BLUR_SCORE=35
MIN_BRIGHTNESS=35
MAX_BRIGHTNESS=245
MAX_DARK_PIXEL_RATIO=0.72
MAX_BRIGHT_PIXEL_RATIO=0.80
MIN_VISIBLE_PLANT_RATIO=0.08

```

## .env.example

```text
SECRET_KEY=change-me-to-a-long-random-value
FLASK_DEBUG=false
DEBUG_MODE=false

# Optional live weather integration. Leave blank to use manual weather fields.
OPENWEATHER_API_KEY=
WEATHER_TIMEOUT_SECONDS=6
INDIA_LOCATIONS_PATH=../data/india_locations.json

# Paths are relative to this app directory unless absolute.
CROP_MODEL_PATH=models/RandomForest.pkl
CROP_TRAINING_DATA_PATH=../Data-processed/crop_recommendation.csv
DISEASE_MODEL_PATH=models/plant_disease_model.pth
DISEASE_KERAS_MODEL_PATH=models/best_model.keras
DISEASE_CLASS_INDICES_PATH=models/class_indices.json
DISEASE_PREPROCESSING_CONFIG_PATH=models/preprocessing_config.json
DISEASE_CONFIDENCE_THRESHOLD=0.85
DISEASE_WARNING_CONFIDENCE_THRESHOLD=0.80
DISEASE_TOP3_CONFIDENCE_THRESHOLD=0.60
DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD=0.60
DISEASE_CROP_CONFIDENCE_THRESHOLD=0.55
DISEASE_TEMPERATURE=1.30
FERTILIZER_TARGETS_PATH=Data/crop_npk_targets.json
FERTILIZER_RECOMMENDATIONS_PATH=Data/fertilizer_recommendations.json
FERTILIZER_TOLERANCE_UNITS=10

MAX_UPLOAD_BYTES=5242880
ALLOWED_IMAGE_EXTENSIONS=jpg,jpeg,png,webp

PLANT_CONFIDENCE_THRESHOLD=0.80
MIN_IMAGE_WIDTH=224
MIN_IMAGE_HEIGHT=224
MIN_BLUR_SCORE=35
MIN_BRIGHTNESS=35
MAX_BRIGHTNESS=245
MAX_DARK_PIXEL_RATIO=0.72
MAX_BRIGHT_PIXEL_RATIO=0.80
MIN_VISIBLE_PLANT_RATIO=0.08

```

## data/india_locations.json

```json
{
  "Andaman & Nicobar Islands": [
    "Port Blair",
    "Diglipur",
    "Mayabunder",
    "Rangat",
    "Hut Bay",
    "Car Nicobar",
    "Campbell Bay"
  ],
  "Andhra Pradesh": [
    "Vijayawada",
    "Guntur",
    "Nellore",
    "Kurnool",
    "Anantapur",
    "Kadapa",
    "Tirupati",
    "Chittoor",
    "Rajahmundry",
    "Kakinada",
    "Eluru",
    "Ongole",
    "Srikakulam",
    "Vizianagaram",
    "Visakhapatnam",
    "Amaravati",
    "Machilipatnam",
    "Nandyal"
  ],
  "Arunachal Pradesh": [
    "Itanagar",
    "Naharlagun",
    "Pasighat",
    "Ziro",
    "Bomdila",
    "Tawang",
    "Aalo",
    "Tezu",
    "Roing",
    "Namsai",
    "Changlang",
    "Khonsa"
  ],
  "Assam": [
    "Guwahati",
    "Dibrugarh",
    "Jorhat",
    "Tezpur",
    "Silchar",
    "Nagaon",
    "Barpeta",
    "Goalpara",
    "Dhubri",
    "Kokrajhar",
    "Sivasagar",
    "Tinsukia",
    "Lakhimpur",
    "Dhemaji",
    "Golaghat",
    "Karimganj"
  ],
  "Bihar": [
    "Patna",
    "Gaya",
    "Bhagalpur",
    "Muzaffarpur",
    "Purnia",
    "Darbhanga",
    "Chhapra",
    "Siwan",
    "Motihari",
    "Bettiah",
    "Samastipur",
    "Begusarai",
    "Munger",
    "Katihar",
    "Araria",
    "Kishanganj",
    "Nalanda",
    "Buxar",
    "Bhojpur"
  ],
  "Chandigarh": [
    "Chandigarh",
    "Manimajra"
  ],
  "Chhattisgarh": [
    "Raipur",
    "Bilaspur",
    "Durg",
    "Rajnandgaon",
    "Korba",
    "Raigarh",
    "Jagdalpur",
    "Ambikapur",
    "Mahasamund",
    "Dhamtari",
    "Kanker",
    "Balod",
    "Kawardha",
    "Janjgir"
  ],
  "Dadra & Nagar Haveli and Daman & Diu": [
    "Silvassa",
    "Daman",
    "Diu",
    "Khanvel",
    "Naroli",
    "Dadra"
  ],
  "Delhi": [
    "New Delhi",
    "Delhi",
    "Najafgarh",
    "Narela",
    "Mehrauli",
    "Shahdara",
    "Bawana",
    "Alipur"
  ],
  "Goa": [
    "Panaji",
    "Margao",
    "Mapusa",
    "Ponda",
    "Bicholim",
    "Valpoi",
    "Quepem",
    "Canacona",
    "Sanguem",
    "Pernem"
  ],
  "Gujarat": [
    "Ahmedabad",
    "Surat",
    "Vadodara",
    "Rajkot",
    "Junagadh",
    "Jamnagar",
    "Bhavnagar",
    "Anand",
    "Nadiad",
    "Mehsana",
    "Banaskantha",
    "Palanpur",
    "Bharuch",
    "Navsari",
    "Valsad",
    "Porbandar",
    "Amreli",
    "Surendranagar",
    "Kutch",
    "Bhuj",
    "Dahod",
    "Godhra"
  ],
  "Haryana": [
    "Hisar",
    "Karnal",
    "Kurukshetra",
    "Panipat",
    "Sonipat",
    "Rohtak",
    "Jind",
    "Kaithal",
    "Sirsa",
    "Fatehabad",
    "Bhiwani",
    "Mahendragarh",
    "Rewari",
    "Ambala",
    "Yamunanagar",
    "Gurugram",
    "Faridabad"
  ],
  "Himachal Pradesh": [
    "Shimla",
    "Mandi",
    "Kangra",
    "Dharamshala",
    "Solan",
    "Una",
    "Hamirpur",
    "Bilaspur",
    "Kullu",
    "Chamba",
    "Sirmaur",
    "Nahan",
    "Kinnaur"
  ],
  "Jammu & Kashmir": [
    "Srinagar",
    "Jammu",
    "Anantnag",
    "Baramulla",
    "Pulwama",
    "Kupwara",
    "Budgam",
    "Kathua",
    "Udhampur",
    "Rajouri",
    "Poonch",
    "Kulgam",
    "Shopian",
    "Bandipora"
  ],
  "Jharkhand": [
    "Ranchi",
    "Jamshedpur",
    "Dhanbad",
    "Bokaro",
    "Hazaribagh",
    "Deoghar",
    "Dumka",
    "Giridih",
    "Palamu",
    "Garhwa",
    "Gumla",
    "Lohardaga",
    "Chaibasa",
    "Simdega",
    "Godda",
    "Pakur"
  ],
  "Karnataka": [
    "Bengaluru",
    "Mysuru",
    "Belagavi",
    "Dharwad",
    "Hubballi",
    "Shivamogga",
    "Hassan",
    "Chikkamagaluru",
    "Mandya",
    "Raichur",
    "Bidar",
    "Ballari",
    "Tumakuru",
    "Vijayapura",
    "Kalaburagi",
    "Davangere",
    "Chitradurga",
    "Koppal",
    "Gadag",
    "Haveri",
    "Udupi",
    "Mangaluru",
    "Chamarajanagar"
  ],
  "Kerala": [
    "Thiruvananthapuram",
    "Kollam",
    "Pathanamthitta",
    "Alappuzha",
    "Kottayam",
    "Idukki",
    "Ernakulam",
    "Thrissur",
    "Palakkad",
    "Malappuram",
    "Kozhikode",
    "Wayanad",
    "Kannur",
    "Kasaragod",
    "Kochi"
  ],
  "Ladakh": [
    "Leh",
    "Kargil",
    "Nubra",
    "Zanskar",
    "Drass",
    "Diskit"
  ],
  "Lakshadweep": [
    "Kavaratti",
    "Agatti",
    "Minicoy",
    "Andrott",
    "Kalpeni",
    "Amini",
    "Kadmat"
  ],
  "Madhya Pradesh": [
    "Bhopal",
    "Indore",
    "Jabalpur",
    "Gwalior",
    "Ujjain",
    "Sagar",
    "Rewa",
    "Satna",
    "Chhindwara",
    "Sehore",
    "Vidisha",
    "Hoshangabad",
    "Narmadapuram",
    "Khandwa",
    "Khargone",
    "Mandsaur",
    "Ratlam",
    "Dhar",
    "Betul",
    "Morena"
  ],
  "Maharashtra": [
    "Mumbai",
    "Pune",
    "Nashik",
    "Nagpur",
    "Kolhapur",
    "Satara",
    "Sangli",
    "Ahmednagar",
    "Aurangabad",
    "Solapur",
    "Akola",
    "Amravati",
    "Wardha",
    "Jalgaon",
    "Latur",
    "Nanded",
    "Parbhani",
    "Beed",
    "Osmanabad",
    "Yavatmal",
    "Chandrapur",
    "Bhandara",
    "Gondia",
    "Ratnagiri",
    "Sindhudurg"
  ],
  "Manipur": [
    "Imphal",
    "Bishnupur",
    "Thoubal",
    "Churachandpur",
    "Ukhrul",
    "Senapati",
    "Tamenglong",
    "Chandel",
    "Kakching",
    "Jiribam"
  ],
  "Meghalaya": [
    "Shillong",
    "Tura",
    "Jowai",
    "Nongpoh",
    "Nongstoin",
    "Williamnagar",
    "Baghmara",
    "Mawkyrwat",
    "Ampati",
    "Resubelpara"
  ],
  "Mizoram": [
    "Aizawl",
    "Lunglei",
    "Champhai",
    "Kolasib",
    "Serchhip",
    "Mamit",
    "Saiha",
    "Lawngtlai",
    "Hnahthial",
    "Saitual"
  ],
  "Nagaland": [
    "Kohima",
    "Dimapur",
    "Mokokchung",
    "Wokha",
    "Tuensang",
    "Mon",
    "Zunheboto",
    "Phek",
    "Kiphire",
    "Longleng",
    "Peren"
  ],
  "Odisha": [
    "Bhubaneswar",
    "Cuttack",
    "Sambalpur",
    "Berhampur",
    "Balasore",
    "Baripada",
    "Keonjhar",
    "Koraput",
    "Rayagada",
    "Kalahandi",
    "Bolangir",
    "Bargarh",
    "Puri",
    "Dhenkanal",
    "Angul",
    "Kendrapara",
    "Bhadrak",
    "Jajpur",
    "Nabarangpur",
    "Malkangiri"
  ],
  "Puducherry": [
    "Puducherry",
    "Karaikal",
    "Mahe",
    "Yanam",
    "Villianur",
    "Bahour"
  ],
  "Punjab": [
    "Ludhiana",
    "Amritsar",
    "Patiala",
    "Bathinda",
    "Sangrur",
    "Moga",
    "Firozpur",
    "Gurdaspur",
    "Jalandhar",
    "Hoshiarpur",
    "Kapurthala",
    "Muktsar",
    "Faridkot",
    "Barnala",
    "Fazilka",
    "Tarn Taran",
    "Rupnagar",
    "Pathankot"
  ],
  "Rajasthan": [
    "Jaipur",
    "Jodhpur",
    "Kota",
    "Udaipur",
    "Ajmer",
    "Bikaner",
    "Alwar",
    "Bharatpur",
    "Sikar",
    "Jhunjhunu",
    "Churu",
    "Sri Ganganagar",
    "Hanumangarh",
    "Nagaur",
    "Pali",
    "Barmer",
    "Jaisalmer",
    "Bundi",
    "Tonk",
    "Sawai Madhopur",
    "Dausa"
  ],
  "Sikkim": [
    "Gangtok",
    "Namchi",
    "Gyalshing",
    "Mangan",
    "Pakyong",
    "Soreng",
    "Rangpo",
    "Ravangla"
  ],
  "Tamil Nadu": [
    "Chennai",
    "Coimbatore",
    "Madurai",
    "Tiruchirappalli",
    "Thanjavur",
    "Erode",
    "Salem",
    "Tirunelveli",
    "Vellore",
    "Dindigul",
    "Cuddalore",
    "Villupuram",
    "Nagapattinam",
    "Thiruvarur",
    "Karur",
    "Namakkal",
    "Tiruppur",
    "Dharmapuri",
    "Krishnagiri",
    "Theni",
    "Sivaganga",
    "Ramanathapuram",
    "Kanyakumari",
    "Pudukkottai"
  ],
  "Telangana": [
    "Hyderabad",
    "Warangal",
    "Nizamabad",
    "Karimnagar",
    "Khammam",
    "Mahbubnagar",
    "Nalgonda",
    "Adilabad",
    "Siddipet",
    "Medak",
    "Sangareddy",
    "Jagtial",
    "Suryapet",
    "Mahabubabad",
    "Kamareddy",
    "Gadwal"
  ],
  "Tripura": [
    "Agartala",
    "Udaipur",
    "Dharmanagar",
    "Kailashahar",
    "Ambassa",
    "Khowai",
    "Belonia",
    "Sonamura",
    "Sabroom"
  ],
  "Uttar Pradesh": [
    "Lucknow",
    "Kanpur",
    "Varanasi",
    "Prayagraj",
    "Agra",
    "Meerut",
    "Bareilly",
    "Gorakhpur",
    "Aligarh",
    "Moradabad",
    "Saharanpur",
    "Jhansi",
    "Ayodhya",
    "Sitapur",
    "Hardoi",
    "Lakhimpur Kheri",
    "Shahjahanpur",
    "Basti",
    "Azamgarh",
    "Jaunpur",
    "Ghazipur",
    "Ballia",
    "Deoria",
    "Etawah",
    "Mainpuri",
    "Farrukhabad",
    "Unnao",
    "Barabanki",
    "Sultanpur",
    "Bahraich"
  ],
  "Uttarakhand": [
    "Dehradun",
    "Haridwar",
    "Roorkee",
    "Haldwani",
    "Rudrapur",
    "Kashipur",
    "Pithoragarh",
    "Almora",
    "Nainital",
    "Chamoli",
    "Uttarkashi",
    "Tehri",
    "Pauri",
    "Bageshwar"
  ],
  "West Bengal": [
    "Kolkata",
    "Howrah",
    "Hooghly",
    "Burdwan",
    "Asansol",
    "Durgapur",
    "Bankura",
    "Purulia",
    "Midnapore",
    "Medinipur",
    "West Medinipur",
    "East Medinipur",
    "Purba Medinipur",
    "Jhargram",
    "Nadia",
    "Murshidabad",
    "Malda",
    "Cooch Behar",
    "Jalpaiguri",
    "Darjeeling",
    "Birbhum",
    "South 24 Parganas",
    "North 24 Parganas",
    "Siliguri",
    "Alipurduar",
    "Raiganj",
    "Kalimpong"
  ]
}

```

## README.md

```markdown
# Harvestify

Harvestify is a Flask agriculture decision-support app for:

- Crop recommendation from NPK, pH, rainfall, and weather data.
- Fertilizer suggestions from crop nutrient targets.
- Plant disease screening from uploaded crop or leaf images.

This modernization targets Python 3.11 and Python 3.12 with Flask 3.x.

## Important Safety Note

This project is a proof of concept. Do not use predictions as the only basis for farming, medical, financial, or food-safety decisions. Confirm recommendations with local agriculture experts and validated soil or crop tests.

## Modern Project Structure

```text
app/
  app.py
  config.py
  requirements.txt
  .env.example
  models/
  Data/
  services/
    crop_service.py
    disease_service.py
    fertilizer_service.py
  utils/
    helpers.py
    image_validation.py
    model.py
    disease.py
    fertilizer.py
  static/
    css/app.css
    js/app.js
    images/
  templates/
data/
  india_locations.json
```

## Setup

```powershell
cd C:\Harvestify-master\app
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set:

```text
OPENWEATHER_API_KEY=your_openweather_key
SECRET_KEY=your-long-random-secret
DEBUG_MODE=false
```

Keep `DEBUG_MODE=false` for production. When it is false, Harvestify hides developer-oriented details such as model loading diagnostics, weather integration status, and backend configuration messages from the UI.

Run locally:

```powershell
python app.py
```

Open the local URL printed by Flask, usually `http://127.0.0.1:5000`.

## API / JSON Responses

Any prediction route can return JSON by adding `?format=json` or sending an `Accept: application/json` header.

Disease invalid image response:

```json
{
  "status": "invalid_image",
  "message": "Please upload a clear plant or leaf image. The uploaded image does not appear to be a valid crop/plant image.",
  "prediction": null
}
```

## Crop Recommendation Weather Fallback

Crop recommendation no longer depends completely on OpenWeather.

- If `OPENWEATHER_API_KEY` is set, the app tries to fetch live temperature and humidity from the selected `City, State, India` location.
- If OpenWeather succeeds, prediction uses live weather.
- If OpenWeather fails because of an invalid key, bad city name, timeout, or network issue, prediction falls back to manually entered temperature and humidity.
- If no API key is set, prediction uses manual temperature and humidity directly.
- The crop form uses searchable State and Agricultural City dropdowns backed by `data/india_locations.json`.

The final crop model input always includes:

```text
Nitrogen, Phosphorous, Potassium, Temperature, Humidity, pH, Rainfall
```

Try this manual test input:

```text
Nitrogen: 90
Phosphorous: 42
Potassium: 43
Temperature: 28
Humidity: 70
pH: 6.5
Rainfall: 200
State: West Bengal
City: Kolkata
```

Backend logs include OpenWeather status code, city, and fallback reason, but never print the API key.

## India Location Dataset

Crop recommendation no longer accepts free-text city names. The UI loads all Indian states and union territories from `data/india_locations.json`, then filters agricultural cities/districts after a state is selected. The backend validates both fields again before prediction.

To add or update cities, edit `data/india_locations.json`:

```json
{
  "West Bengal": ["Kolkata", "Midnapore", "Bankura"],
  "Karnataka": ["Bengaluru", "Mandya", "Mysuru"]
}
```

Keep state names unique, keep each city as a string, and restart Flask after changing the file. If the file is moved, update `INDIA_LOCATIONS_PATH` in `.env`.

Disease low-confidence response:

```json
{
  "status": "uncertain_prediction",
  "message": "Disease could not be identified with enough confidence. Please upload a clearer leaf image or consult an agriculture expert.",
  "prediction": null
}
```

## Disease Image Validation

The disease screen supports both image upload and device camera capture. The backend validates both sources before disease prediction. It checks:

- File extension and upload size.
- Image decoding safety.
- Minimum image dimensions.
- Blur and brightness.
- Visible plant/leaf/crop area.
- Plant/leaf confidence threshold.
- Disease model confidence threshold.

Frontend validation is only a convenience. Backend validation is mandatory and cannot be bypassed by posting directly to the route.

Camera capture uses browser `getUserMedia` APIs. It supports desktop webcams and mobile cameras, including front/rear camera switching where the device and browser allow it. Captured frames are submitted as image data and processed by the same validation and prediction pipeline as uploaded files.

## Disease Crop Verification and Confidence Gates

Disease prediction now uses a safer two-stage decision path:

1. Validate that the image is a clear plant, leaf, or crop image.
2. Estimate the crop from the disease model class probabilities.
3. Run disease selection only inside the detected crop's disease classes.

This prevents combinations such as a grape disease being shown for a non-grape crop. If the crop score is too low, the app returns `unknown_crop`. If disease confidence is weak, the app shows top-3 candidates or an uncertain result instead of forcing a disease name.

Confidence behavior:

- `>= 85%`: final prediction with treatment/prevention.
- `70% - 84%`: prediction with a visual verification warning.
- `60% - 69%`: top-3 possible diseases only.
- `< 60%`: no confident disease prediction.

`DISEASE_TEMPERATURE` applies configurable temperature scaling to soften overconfident probabilities. For best production accuracy, train and export a calibrated temperature from validation data.

## Dark Mode, Light Mode, and Local History

The UI includes a global light/dark theme system built with CSS variables. Use the sun/moon toggle in the navigation bar to switch themes without refreshing. The selected theme is saved in `localStorage`; when no preference is saved, the app follows the browser's `prefers-color-scheme` setting.

The dashboard also shows recent prediction history stored locally in the browser. This history can be viewed, downloaded as JSON, deleted one at a time, or cleared entirely. It does not require a backend database and does not upload history data anywhere.

## Disease Model Training and Accuracy Upgrade

The disease module now supports a production Keras model exported from a repeatable training pipeline. The app looks for:

```text
app/models/best_model.keras
app/models/class_indices.json
app/models/preprocessing_config.json
```

If those files exist, Flask uses them for disease prediction. If they are missing, Flask falls back to the legacy PyTorch `plant_disease_model.pth` without crashing.

Training scripts are in `app/training/`:

- `dataset_audit.py`
- `split_dataset.py`
- `train_disease_models.py`
- `evaluate_disease_model.py`
- `test_model_accuracy.py`
- `test_inference_pipeline.py`
- `test_invalid_images.py`

Start with:

```powershell
cd C:\Harvestify-modernized\app
pip install -r requirements-training.txt
python training\dataset_audit.py --dataset-dir C:\path\to\disease_dataset --output-dir artifacts\dataset_audit
python training\split_dataset.py --dataset-dir C:\path\to\disease_dataset --output-dir artifacts\disease_split
python training\train_disease_models.py --split-dir artifacts\disease_split --output-dir artifacts\disease_training
```

See `app/training/DISEASE_TRAINING_README.md` for the full workflow.

## Crop Problem Detection Model

For better real-world accuracy, use the newer crop problem pipeline:

- `app/training/dataset_cleaning.py`
- `app/training/dataset_split.py`
- `app/training/train_model.py`
- `app/training/calibrate_confidence.py`
- `app/training/evaluate_model.py`
- `app/training/predict.py`

This trains one model for crop disease, insect pest, healthy leaf, and unknown/unsupported image classes. It exports the same Flask artifacts:

```text
app/models/best_model.keras
app/models/class_indices.json
app/models/preprocessing_config.json
```

See `app/training/CROP_PROBLEM_TRAINING_README.md` for the full dataset layout and commands.

For the production EfficientNetV2-B3 training/export pipeline with multi-dataset merge, pHash deduplication, advanced augmentation, Grad-CAM support, and SavedModel/ONNX/TFLite export, see:

```text
app/training/PRODUCTION_DISEASE_MODEL_README.md
```

## Model Compatibility

The disease module prefers an exported Keras model and falls back to the PyTorch `.pth` state dict. The crop model remains an old scikit-learn pickle. The app now avoids crashing when model files or packages are missing, but the crop pickle may need retraining or re-exporting if modern scikit-learn cannot unpickle it.

For long-term stability, retrain/export the crop model with the same scikit-learn version used in production, or migrate it to a stable model format.

## Environment Variables

See `.env.example` for all supported settings:

- `OPENWEATHER_API_KEY`
- `SECRET_KEY`
- `DEBUG_MODE`
- `INDIA_LOCATIONS_PATH`
- `CROP_MODEL_PATH`
- `CROP_TRAINING_DATA_PATH`
- `DISEASE_MODEL_PATH`
- `DISEASE_KERAS_MODEL_PATH`
- `DISEASE_CLASS_INDICES_PATH`
- `DISEASE_PREPROCESSING_CONFIG_PATH`
- `DISEASE_CROP_CONFIDENCE_THRESHOLD`
- `DISEASE_TEMPERATURE`
- `DISEASE_WARNING_CONFIDENCE_THRESHOLD`
- `DISEASE_TOP3_CONFIDENCE_THRESHOLD`
- `DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD`
- `FERTILIZER_TARGETS_PATH`
- `FERTILIZER_RECOMMENDATIONS_PATH`
- `FERTILIZER_TOLERANCE_UNITS`
- `MAX_UPLOAD_BYTES`
- `MAX_BRIGHTNESS`
- `MAX_BRIGHT_PIXEL_RATIO`
- `PLANT_CONFIDENCE_THRESHOLD`
- `DISEASE_CONFIDENCE_THRESHOLD`

## Verification

Recommended checks after installing dependencies:

```powershell
python -m compileall .
python app.py
```

Then test:

- `/`
- `/crop-recommend`
- `/fertilizer`
- `/disease-predict`
- `/health`
- Invalid crop/fertilizer form values.
- Missing model files.
- Valid plant image upload.
- Non-plant image upload.

## Crop Model Compatibility Fix

The bundled crop pickle was created with an older scikit-learn release. On Python 3.11/3.12 with modern scikit-learn, the app now catches that incompatibility and trains a local fallback crop model from `Data-processed/crop_recommendation.csv`.

If the dashboard shows Crop as ready with `csv_fallback`, the app is working normally. For production, retrain and export a fresh crop model using the same scikit-learn version installed in production.

## Fertilizer Nutrient Tolerance

The fertilizer module compares current NPK values with crop targets using a configurable tolerance band. By default, values within `+/- 10` units of the target are treated as balanced.

Example for Rice target `N=80`:

- `70-90`: Balanced
- `<70`: Low
- `>90`: High

Change the tolerance with:

```text
FERTILIZER_TOLERANCE_UNITS=10
```

Recommendation text is stored in `app/Data/fertilizer_recommendations.json`, so nutrient advice can be updated without changing service code.

Crop NPK target values are stored in `app/Data/crop_npk_targets.json`. The old `app/Data/fertilizer.csv` file is no longer used by the application because it only allowed a single hardcoded target row per crop and had outdated values for crops such as maize and cotton.

```

## PROJECT_STRUCTURE.txt

```text
Folder PATH listing
Volume serial number is 00000199 D821:D7C7
C:\USERS\AVIKB\DOCUMENTS\CODEX\2026-06-23\ION\OUTPUTS\HARVESTIFY-MODERNIZED
|   .env.example
|   .gitignore
|   CONTRIBUTING.md
|   FULL_UPDATED_CODE.md
|   LICENSE
|   PROJECT_STRUCTURE.txt
|   README.md
|   requirements.txt
|   RUN_WINDOWS_ANACONDA.md
|   
+---app
|   |   .env.example
|   |   app.py
|   |   config.py
|   |   Procfile
|   |   requirements-training.txt
|   |   requirements.txt
|   |   runtime.txt
|   |   
|   +---Data
|   |       crop_npk_targets.json
|   |       fertilizer_recommendations.json
|   |       
|   +---models
|   |       plant_disease_model.pth
|   |       RandomForest.pkl
|   |       
|   +---services
|   |       crop_service.py
|   |       disease_service.py
|   |       fertilizer_service.py
|   |       __init__.py
|   |       
|   +---static
|   |   +---css
|   |   |       app.css
|   |   |       bootstrap.css
|   |   |       font-awesome.min.css
|   |   |       style.css
|   |   |       
|   |   +---images
|   |   |       1.jpg
|   |   |       2.jpg
|   |   |       3.jpg
|   |   |       5.jpg
|   |   |       core.jpg
|   |   |       crop_background.jpg
|   |   |       farm_background.jpg
|   |   |       farm_background_1.jpg
|   |   |       favicon.ico
|   |   |       harvestify-logo.svg
|   |   |       logo.jpg
|   |   |       logo.png
|   |   |       move-top.png
|   |   |       s2.jpg
|   |   |       s3.jpg
|   |   |       s4.jpg
|   |   |       
|   |   +---js
|   |   |       app.js
|   |   |       
|   |   \---scripts
|   |           cities.js
|   |           
|   +---templates
|   |       crop-result.html
|   |       crop.html
|   |       disease-result.html
|   |       disease.html
|   |       error.html
|   |       fertilizer-result.html
|   |       fertilizer.html
|   |       index.html
|   |       layout.html
|   |       test_components.html
|   |       try_again.html
|   |       
|   +---tests
|   |       test_crop_service.py
|   |       test_disease_frontend.py
|   |       test_disease_service.py
|   |       test_fertilizer_service.py
|   |       __init__.py
|   |       
|   +---training
|   |   |   calibrate_confidence.py
|   |   |   CROP_PROBLEM_TRAINING_README.md
|   |   |   dataset_audit.py
|   |   |   dataset_cleaning.py
|   |   |   dataset_merge.py
|   |   |   dataset_split.py
|   |   |   disease_training_common.py
|   |   |   DISEASE_TRAINING_README.md
|   |   |   evaluate_disease_model.py
|   |   |   evaluate_model.py
|   |   |   export_model.py
|   |   |   predict.py
|   |   |   PRODUCTION_DISEASE_MODEL_README.md
|   |   |   split_dataset.py
|   |   |   test_inference_pipeline.py
|   |   |   test_invalid_images.py
|   |   |   test_model_accuracy.py
|   |   |   train_disease_models.py
|   |   |   train_model.py
|   |   |   train_production_model.py
|   |   |   __init__.py
|   |   |   
|   |   \---__pycache__
|   |           disease_training_common.cpython-313.pyc
|   |           
|   \---utils
|       |   disease.py
|       |   gradcam.py
|       |   helpers.py
|       |   image_validation.py
|       |   model.py
|       |   problem_taxonomy.py
|       |   __init__.py
|       |   
|       \---__pycache__
|               problem_taxonomy.cpython-313.pyc
|               __init__.cpython-313.pyc
|               
+---Data-processed
|       crop_recommendation.csv
|       fertilizer.csv
|       
+---data
|       india_locations.json
|       
+---Data-raw
|       cpdata.csv
|       Fertilizer.csv
|       FertilizerData.csv
|       MergeFileCrop.csv
|       raw_districtwise_yield_data.csv
|       
+---models
|       DecisionTree.pkl
|       NBClassifier.pkl
|       plant_disease_model.pth
|       RandomForest.pkl
|       SVMClassifier.pkl
|       XGBoost.pkl
|       
\---notebooks
        Crop_data_prep.ipynb
        Crop_data_preparation.ipynb
        Crop_Recommendation_Model.ipynb
        Final_recommendationdata_creation.ipynb
        plant-disease-classification-resnet-99-2.ipynb
        

```
