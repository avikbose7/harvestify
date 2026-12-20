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
