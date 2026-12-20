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
    crop_health_api_key: str
    crop_health_api_url: str
    crop_health_api_timeout_seconds: float
    crop_health_api_min_confidence: float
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
        crop_health_api_key=os.getenv("CROP_HEALTH_API_KEY", "").strip(),
        crop_health_api_url=os.getenv(
            "CROP_HEALTH_API_URL",
            "https://crop.kindwise.com/api/v1/identification",
        ).strip(),
        crop_health_api_timeout_seconds=_float_env("CROP_HEALTH_API_TIMEOUT_SECONDS", 20.0),
        crop_health_api_min_confidence=_float_env("CROP_HEALTH_API_MIN_CONFIDENCE", 0.70),
        disease_warning_confidence_threshold=_float_env("DISEASE_WARNING_CONFIDENCE_THRESHOLD", 0.80),
        disease_top3_confidence_threshold=_float_env("DISEASE_TOP3_CONFIDENCE_THRESHOLD", 0.60),
        disease_uncertain_confidence_threshold=_float_env("DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD", 0.60),
        disease_crop_confidence_threshold=_float_env("DISEASE_CROP_CONFIDENCE_THRESHOLD", 0.35),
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
