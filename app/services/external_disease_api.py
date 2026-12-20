from __future__ import annotations

import base64
import io
import logging
from dataclasses import dataclass, field
from typing import Any

import requests
from PIL import Image

from config import Settings
from utils.helpers import ServiceResult
from utils.image_validation import ImageValidationResult


logger = logging.getLogger(__name__)


PEST_KEYWORDS = {
    "aphid",
    "borer",
    "caterpillar",
    "insect",
    "mealybug",
    "mite",
    "scale",
    "thrip",
    "whitefly",
}
NUTRIENT_KEYWORDS = {
    "deficiency",
    "nutrient",
    "nitrogen",
    "phosphorus",
    "phosphorous",
    "potassium",
    "magnesium",
    "iron",
    "zinc",
}
UNKNOWN_KEYWORDS = {
    "unknown",
    "unsupported",
    "non leaf",
    "non-leaf",
    "not a plant",
    "unclear",
}


@dataclass
class ExternalDiseasePrediction:
    crop_detected: str
    crop_confidence: float
    diagnosis: str
    confidence: float
    problem_type: str
    top_predictions: list[dict[str, Any]]
    reason: str = ""
    symptoms_visible: list[str] = field(default_factory=list)
    causes: list[str] = field(default_factory=list)
    organic_treatment: list[str] = field(default_factory=list)
    chemical_treatment: list[str] = field(default_factory=list)
    prevention_tips: list[str] = field(default_factory=list)
    recommended_fertilizers: list[str] = field(default_factory=list)
    recommended_pesticides: list[str] = field(default_factory=list)
    severity: str = "Unknown"

    def to_service_result(self, validation: ImageValidationResult, settings: Settings) -> ServiceResult:
        confidence_status = confidence_status_for_external_score(self.confidence, settings)
        confidence_percent = round(self.confidence * 100, 2)
        crop_confidence_percent = round(self.crop_confidence * 100, 2)
        image_confidence_percent = round(validation.confidence * 100, 2)

        payload = {
            "prediction": self.diagnosis,
            "finalPrediction": self.diagnosis,
            "crop_detected": self.crop_detected,
            "cropDetected": self.crop_detected,
            "crop_confidence": crop_confidence_percent,
            "cropConfidence": crop_confidence_percent,
            "problem_type": self.problem_type,
            "problemType": self.problem_type,
            "diagnosis": self.diagnosis,
            "disease_name": self.diagnosis,
            "confidence": confidence_percent,
            "diseaseConfidence": confidence_percent,
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "top_prediction": self.top_predictions[0] if self.top_predictions else {},
            "top_predictions": self.top_predictions,
            "top3Predictions": self.top_predictions,
            "image_label": validation.label,
            "image_confidence": image_confidence_percent,
            "imageValidationScore": image_confidence_percent,
            "image_quality": validation.metrics or {},
            "severity": self.severity,
            "symptoms_visible": self.symptoms_visible,
            "symptoms": self.symptoms_visible,
            "causes": self.causes,
            "reason": self.reason,
            "organic_treatment": self.organic_treatment,
            "chemical_treatment": self.chemical_treatment,
            "prevention_tips": self.prevention_tips,
            "recommended_fertilizers": self.recommended_fertilizers,
            "recommended_pesticides": self.recommended_pesticides,
            "treatment": self.organic_treatment + self.chemical_treatment,
            "prevention": self.prevention_tips,
            "model_backend": "external_crop_health",
        }

        if confidence_status != "high_confidence":
            payload["warning"] = (
                "The result is plausible, but confidence is moderate. Please verify the visible symptoms "
                "before using this result for treatment decisions."
            )
            payload["warningMessage"] = payload["warning"]

        return ServiceResult("success", "Disease prediction completed.", data=payload)


class CropHealthApiClient:
    """Optional external crop-health analyzer.

    The local model remains the fallback. API failures are logged for operators
    and are never shown directly to users.
    """

    def __init__(self, settings: Settings, session: requests.Session | None = None) -> None:
        self.settings = settings
        self.session = session or requests.Session()

    @property
    def enabled(self) -> bool:
        return bool(self.settings.crop_health_api_key and self.settings.crop_health_api_url)

    def predict(self, validation: ImageValidationResult) -> ServiceResult | None:
        if not self.enabled or validation.image is None:
            return None

        try:
            response = self.session.post(
                self.settings.crop_health_api_url,
                json=self._build_payload(validation.image),
                headers={
                    "Api-Key": self.settings.crop_health_api_key,
                    "Content-Type": "application/json",
                },
                timeout=self.settings.crop_health_api_timeout_seconds,
            )
        except requests.RequestException as exc:
            logger.warning("External crop-health request failed: %s", exc)
            return None

        if response.status_code < 200 or response.status_code >= 300:
            logger.warning(
                "External crop-health request returned status=%s. Falling back to local model.",
                response.status_code,
            )
            return None

        try:
            data = response.json()
        except ValueError:
            logger.warning("External crop-health response was not valid JSON.")
            return None

        prediction = normalize_crop_health_response(data)
        if prediction is None:
            logger.warning("External crop-health response did not contain usable suggestions.")
            return None

        if prediction.confidence < self.settings.crop_health_api_min_confidence:
            logger.info(
                "External crop-health confidence %.3f below configured threshold %.3f.",
                prediction.confidence,
                self.settings.crop_health_api_min_confidence,
            )
            return None

        return prediction.to_service_result(validation, self.settings)

    def _build_payload(self, image: Image.Image) -> dict[str, Any]:
        data_url = image_to_data_url(image)
        return {
            "images": [data_url],
            "similar_images": True,
            "details": [
                "description",
                "symptoms",
                "cause",
                "treatment",
                "prevention",
                "severity",
                "classification",
                "common_names",
            ],
        }


def image_to_data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=92)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def normalize_crop_health_response(data: dict[str, Any]) -> ExternalDiseasePrediction | None:
    crop_suggestions = collect_suggestions(data, {"crop", "crops", "plant", "plants", "classification", "species"})
    problem_suggestions = collect_suggestions(
        data,
        {"disease", "diseases", "health", "problems", "problem", "pest", "pests", "diagnosis"},
    )

    crop_name, crop_confidence = best_crop(crop_suggestions)
    normalized_predictions = normalize_problem_suggestions(problem_suggestions, crop_name)
    if not normalized_predictions:
        normalized_predictions = normalize_problem_suggestions(collect_suggestions(data, {"suggestions"}), crop_name)

    if not normalized_predictions:
        return None

    top = normalized_predictions[0]
    details = top.get("_details", {})
    diagnosis = str(top["diagnosis"])
    crop_detected = str(top.get("crop_detected") or crop_name or "Unknown")
    problem_type = str(top.get("problem_type") or infer_problem_type(diagnosis))
    confidence = float(top.get("confidence_raw", 0.0))

    return ExternalDiseasePrediction(
        crop_detected=crop_detected,
        crop_confidence=crop_confidence or confidence,
        diagnosis=diagnosis,
        confidence=confidence,
        problem_type=problem_type,
        top_predictions=[without_private_fields(item) for item in normalized_predictions[:3]],
        reason=first_text(details, ("description", "cause", "url")),
        symptoms_visible=text_list(first_existing(details, ("symptoms", "symptom"))),
        causes=text_list(first_existing(details, ("cause", "causes", "description"))),
        organic_treatment=text_list(first_existing(details, ("biological_treatment", "organic_treatment", "treatment"))),
        chemical_treatment=text_list(first_existing(details, ("chemical_treatment", "treatment"))),
        prevention_tips=text_list(first_existing(details, ("prevention", "preventive_measures"))),
        recommended_fertilizers=text_list(first_existing(details, ("fertilizer", "fertilizers"))),
        recommended_pesticides=text_list(first_existing(details, ("pesticide", "pesticides"))),
        severity=severity_from_details(details, confidence),
    )


def collect_suggestions(data: Any, key_hints: set[str]) -> list[dict[str, Any]]:
    suggestions: list[dict[str, Any]] = []

    def visit(node: Any, parent_key: str = "") -> None:
        if isinstance(node, dict):
            if "suggestions" in node and isinstance(node["suggestions"], list):
                if key_matches(parent_key, key_hints) or key_hints == {"suggestions"}:
                    suggestions.extend(item for item in node["suggestions"] if isinstance(item, dict))
            for key, value in node.items():
                key_text = str(key).lower()
                if isinstance(value, list) and key_matches(key_text, key_hints):
                    suggestions.extend(item for item in value if isinstance(item, dict))
                visit(value, key_text)
        elif isinstance(node, list):
            for item in node:
                visit(item, parent_key)

    visit(data)
    return dedupe_suggestions(suggestions)


def key_matches(key: str, hints: set[str]) -> bool:
    key_text = key.lower()
    return any(hint in key_text for hint in hints)


def dedupe_suggestions(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in items:
        name = suggestion_name(item).lower()
        confidence = str(probability(item))
        key = f"{name}:{confidence}"
        if name and key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def best_crop(suggestions: list[dict[str, Any]]) -> tuple[str, float]:
    best_name = "Unknown"
    best_score = 0.0
    for item in suggestions:
        name = suggestion_name(item)
        score = probability(item)
        if name and score > best_score:
            best_name = display_name(name)
            best_score = score
    return best_name, best_score


def normalize_problem_suggestions(suggestions: list[dict[str, Any]], fallback_crop: str) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for item in suggestions:
        diagnosis = display_name(suggestion_name(item))
        if not diagnosis:
            continue
        details = details_for(item)
        crop_name = crop_from_item(item, details) or fallback_crop or "Unknown"
        confidence = probability(item)
        problem_type = problem_type_from_item(item, details, diagnosis)
        normalized.append(
            {
                "class_name": diagnosis,
                "crop_detected": display_name(crop_name),
                "cropDetected": display_name(crop_name),
                "problem_type": problem_type,
                "problemType": problem_type,
                "diagnosis": diagnosis,
                "disease_name": diagnosis,
                "diseaseName": diagnosis,
                "confidence": round(confidence * 100, 2),
                "confidence_raw": confidence,
                "_details": details,
            }
        )
    normalized.sort(key=lambda item: float(item["confidence_raw"]), reverse=True)
    return normalized


def suggestion_name(item: dict[str, Any]) -> str:
    for key in ("name", "common_name", "label", "title", "scientific_name", "disease_name"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    details = details_for(item)
    for key in ("name", "common_name", "local_name"):
        value = details.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def probability(item: dict[str, Any]) -> float:
    for key in ("probability", "confidence", "score", "similarity"):
        value = item.get(key)
        if isinstance(value, (int, float)):
            number = float(value)
            return min(1.0, max(0.0, number / 100.0 if number > 1.0 else number))
    return 0.0


def details_for(item: dict[str, Any]) -> dict[str, Any]:
    details = item.get("details")
    return details if isinstance(details, dict) else {}


def crop_from_item(item: dict[str, Any], details: dict[str, Any]) -> str:
    for container in (item, details):
        for key in ("crop", "plant", "host", "species", "classification"):
            value = container.get(key)
            name = name_from_value(value)
            if name:
                return name
    return ""


def name_from_value(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("name", "common_name", "label", "scientific_name"):
            item = value.get(key)
            if isinstance(item, str) and item.strip():
                return item.strip()
    if isinstance(value, list):
        for item in value:
            name = name_from_value(item)
            if name:
                return name
    return ""


def problem_type_from_item(item: dict[str, Any], details: dict[str, Any], diagnosis: str) -> str:
    for container in (item, details):
        for key in ("problem_type", "type", "category"):
            value = container.get(key)
            if isinstance(value, str) and value.strip():
                normalized = value.strip().lower()
                if "pest" in normalized or "insect" in normalized:
                    return "Pest"
                if "healthy" in normalized:
                    return "Healthy"
                if "unknown" in normalized:
                    return "Unknown"
                if "nutrient" in normalized:
                    return "Nutrient"
                if "disease" in normalized:
                    return "Disease"
    return infer_problem_type(diagnosis)


def infer_problem_type(value: str) -> str:
    text = value.lower().replace("_", " ")
    if any(keyword in text for keyword in UNKNOWN_KEYWORDS):
        return "Unknown"
    if "healthy" in text:
        return "Healthy"
    if any(keyword in text for keyword in PEST_KEYWORDS):
        return "Pest"
    if any(keyword in text for keyword in NUTRIENT_KEYWORDS):
        return "Nutrient"
    return "Disease"


def first_existing(data: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in data:
            return data[key]
    return None


def first_text(data: dict[str, Any], keys: tuple[str, ...]) -> str:
    value = first_existing(data, keys)
    items = text_list(value)
    return items[0] if items else ""


def text_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, dict):
        collected: list[str] = []
        for item in value.values():
            collected.extend(text_list(item))
        return collected
    if isinstance(value, list):
        collected = []
        for item in value:
            collected.extend(text_list(item))
        return collected
    return [str(value)]


def severity_from_details(details: dict[str, Any], confidence: float) -> str:
    severity = first_existing(details, ("severity", "severity_level"))
    if isinstance(severity, str) and severity.strip():
        return display_name(severity)
    if confidence >= 0.90:
        return "High"
    if confidence >= 0.75:
        return "Medium"
    return "Low"


def without_private_fields(item: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in item.items() if not key.startswith("_") and key != "confidence_raw"}


def display_name(value: str) -> str:
    return " ".join(value.replace("_", " ").replace("-", " ").split()).title()


def confidence_status_for_external_score(confidence: float, settings: Settings) -> str:
    if confidence >= settings.disease_confidence_threshold:
        return "high_confidence"
    if confidence >= settings.disease_warning_confidence_threshold:
        return "warning_confidence"
    if confidence >= settings.disease_top3_confidence_threshold:
        return "top3_only"
    return "uncertain"
