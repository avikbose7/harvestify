from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any


SUPPORTED_PROBLEM_CLASSES = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___Healthy",
    "Corn___Cercospora_leaf_spot_Gray_leaf_spot",
    "Corn___Common_rust",
    "Corn___Northern_Leaf_Blight",
    "Corn___Healthy",
    "Grape___Black_rot",
    "Grape___Esca_Black_Measles",
    "Grape___Leaf_blight",
    "Grape___Healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___Healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites",
    "Tomato___Target_Spot",
    "Tomato___Yellow_Leaf_Curl_Virus",
    "Tomato___Mosaic_virus",
    "Tomato___Healthy",
    "Pepper_bell___Bacterial_spot",
    "Pepper_bell___Healthy",
    "Strawberry___Leaf_scorch",
    "Strawberry___Healthy",
    "Pest___Mealybug",
    "Pest___Aphid",
    "Pest___Whitefly",
    "Pest___Scale_insect",
    "Pest___Spider_mite",
    "Unknown___Non_leaf",
    "Unknown___Human",
    "Unknown___Animal",
    "Unknown___Vehicle",
    "Unknown___Building",
    "Unknown___Food",
    "Unknown___Random_object",
    "Unknown___Multiple_unclear_objects",
    "Unknown___Unsupported_crop",
    "Unknown___Blurry_image",
    "Unknown___Dark_image",
    "Unknown___Overexposed_image",
    "Unknown___Unclear_image",
]

CLASS_NAME_ALIASES = {
    "Apple___healthy": "Apple___Healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": "Corn___Cercospora_leaf_spot_Gray_leaf_spot",
    "Corn_(maize)___Common_rust_": "Corn___Common_rust",
    "Corn_(maize)___Northern_Leaf_Blight": "Corn___Northern_Leaf_Blight",
    "Corn_(maize)___healthy": "Corn___Healthy",
    "Grape___Esca_(Black_Measles)": "Grape___Esca_Black_Measles",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": "Grape___Leaf_blight",
    "Grape___healthy": "Grape___Healthy",
    "Pepper,_bell___Bacterial_spot": "Pepper_bell___Bacterial_spot",
    "Pepper,_bell___healthy": "Pepper_bell___Healthy",
    "Potato___healthy": "Potato___Healthy",
    "Strawberry___healthy": "Strawberry___Healthy",
    "Tomato___Spider_mites Two-spotted_spider_mite": "Tomato___Spider_mites",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "Tomato___Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus": "Tomato___Mosaic_virus",
    "Tomato___healthy": "Tomato___Healthy",
    "Unknown___Object": "Unknown___Random_object",
    "Unknown___Random_objects": "Unknown___Random_object",
    "Unknown___Multiple_objects": "Unknown___Multiple_unclear_objects",
    "Unknown___Unclear": "Unknown___Unclear_image",
    "Unknown___Dark": "Unknown___Dark_image",
    "Unknown___Overexposed": "Unknown___Overexposed_image",
}


@dataclass(frozen=True)
class ProblemClassInfo:
    class_name: str
    canonical_class_name: str
    crop_detected: str
    problem_type: str
    diagnosis: str
    is_crop_specific: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def canonical_class_name(class_name: str) -> str:
    return CLASS_NAME_ALIASES.get(class_name, class_name)


def parse_problem_class(class_name: str) -> ProblemClassInfo:
    canonical = canonical_class_name(class_name)
    crop_token, diagnosis_token = split_class_name(canonical)
    crop_display = display_crop_name(crop_token)
    diagnosis = display_diagnosis(diagnosis_token)

    if normalize_crop_name(crop_token) == "pest":
        problem_type = "Pest"
        crop_display = "Unknown"
        is_crop_specific = False
    elif normalize_crop_name(crop_token) == "unknown":
        problem_type = "Unknown"
        crop_display = "Unknown"
        is_crop_specific = False
    elif diagnosis.lower() == "healthy":
        problem_type = "Healthy"
        is_crop_specific = True
    else:
        problem_type = "Disease"
        is_crop_specific = True

    return ProblemClassInfo(
        class_name=class_name,
        canonical_class_name=canonical,
        crop_detected=crop_display,
        problem_type=problem_type,
        diagnosis=diagnosis,
        is_crop_specific=is_crop_specific,
    )


def split_class_name(class_name: str) -> tuple[str, str]:
    parts = class_name.split("___", 1)
    if len(parts) == 1:
        return "Unknown", class_name
    return parts[0], parts[1]


def normalize_crop_name(crop_name: str | None) -> str:
    if not crop_name:
        return ""
    normalized = re.sub(r"[^a-z0-9]+", " ", crop_name.lower()).strip()
    aliases = {
        "corn maize": "corn",
        "pepper bell": "pepper bell",
        "pepper": "pepper bell",
        "cherry including sour": "cherry",
    }
    return aliases.get(normalized, normalized)


def display_crop_name(crop_name: str) -> str:
    key = normalize_crop_name(crop_name)
    display_names = {
        "corn": "Corn",
        "pepper bell": "Pepper Bell",
        "pest": "Unknown",
        "unknown": "Unknown",
    }
    return display_names.get(key, crop_name.replace("_", " ").replace(",", ", ").title())


def display_diagnosis(diagnosis: str) -> str:
    cleaned = diagnosis.replace("_", " ").replace(",", ", ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned.lower() == "healthy":
        return "Healthy"
    return cleaned


def supported_class_report(class_names: list[str]) -> dict[str, Any]:
    canonical = [canonical_class_name(class_name) for class_name in class_names]
    required = set(SUPPORTED_PROBLEM_CLASSES)
    present = set(canonical)
    return {
        "required_count": len(SUPPORTED_PROBLEM_CLASSES),
        "present_count": len(present),
        "missing_required_classes": sorted(required - present),
        "extra_classes": sorted(present - required),
    }
