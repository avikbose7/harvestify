from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import class_names_from_indices, laplacian_variance, read_class_indices
from utils.problem_taxonomy import parse_problem_class


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run standalone Harvestify crop problem prediction.")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", required=True, type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    config = read_json(args.preprocessing_config)
    model = tf.keras.models.load_model(args.model_path, compile=False)
    image = load_image(args.image)
    validation = image_quality_score(image)
    if validation["score"] < 40:
        print(json.dumps(unknown_response("Image quality is too low for reliable prediction.", validation), indent=2))
        return

    array = preprocess_image(tf, image, config)
    probabilities = model.predict(np.expand_dims(array, 0), verbose=0)[0]
    probabilities = apply_temperature(normalize(probabilities), float(config.get("temperature", 1.0)))
    result = build_response(probabilities, class_names, validation, config)
    print(json.dumps(result, indent=2))


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        return json.load(input_file)


def load_image(path: Path) -> Image.Image:
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        image.load()
        return image.convert("RGB")


def image_quality_score(image: Image.Image) -> dict[str, Any]:
    blur_score = laplacian_variance(image)
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    brightness = float(np.mean(gray))
    size_ok = image.width >= 224 and image.height >= 224
    blur_ok = blur_score >= 45
    brightness_ok = 35 <= brightness <= 245
    checks = [size_ok, blur_ok, brightness_ok]
    return {
        "score": round(100 * sum(checks) / len(checks), 2),
        "width": image.width,
        "height": image.height,
        "blur_score": round(float(blur_score), 4),
        "brightness": round(brightness, 2),
        "size_ok": size_ok,
        "blur_ok": blur_ok,
        "brightness_ok": brightness_ok,
    }


def preprocess_image(tf: Any, image: Image.Image, config: dict[str, Any]) -> np.ndarray:
    image_size = config.get("image_size", [224, 224])
    resized = image.resize((int(image_size[0]), int(image_size[1])))
    array = np.asarray(resized, dtype=np.float32)
    if config.get("input_pixel_range") == "0_1":
        array = array / 255.0
    elif not config.get("preprocessing_inside_model", False):
        preprocessing_name = config.get("preprocessing_function")
        if preprocessing_name:
            module = getattr(tf.keras.applications, preprocessing_name)
            array = module.preprocess_input(array)
    return np.asarray(array, dtype=np.float32)


def normalize(probabilities: np.ndarray) -> np.ndarray:
    values = np.clip(np.asarray(probabilities, dtype=np.float64), 0.0, None)
    total = float(np.sum(values))
    if total <= 0:
        return np.full_like(values, 1.0 / max(values.size, 1), dtype=np.float64)
    return values / total


def apply_temperature(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-8, 1.0)) / max(temperature, 1e-6)
    logits -= np.max(logits)
    exp_values = np.exp(logits)
    return exp_values / float(np.sum(exp_values))


def build_response(
    probabilities: np.ndarray,
    class_names: list[str],
    validation: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Any]:
    thresholds = config.get("confidence_thresholds", {})
    high = float(thresholds.get("high", 0.85))
    warning = float(thresholds.get("warning", 0.70))
    top3_threshold = float(thresholds.get("top3", 0.60))
    top_indices = np.argsort(probabilities)[::-1][:3]
    top3 = [prediction_item(class_names[index], probabilities[index]) for index in top_indices]
    best = top3[0]
    confidence = best["confidence"] / 100.0
    if confidence >= high:
        confidence_status = "high_confidence"
    elif confidence >= warning:
        confidence_status = "warning_confidence"
    elif confidence >= top3_threshold:
        confidence_status = "top3_only"
    else:
        confidence_status = "uncertain"

    if confidence_status == "uncertain":
        diagnosis = "Could not predict confidently"
    elif confidence_status == "top3_only":
        diagnosis = "Top-3 possible results only"
    else:
        diagnosis = best["diagnosis"]

    return {
        "crop_detected": best["crop_detected"],
        "problem_type": best["problem_type"],
        "diagnosis": diagnosis,
        "confidence": best["confidence"],
        "top3_predictions": top3,
        "confidence_status": confidence_status,
        "image_validation_score": validation["score"],
        "show_treatment": confidence >= warning and best["problem_type"] != "Unknown",
    }


def prediction_item(class_name: str, probability: float) -> dict[str, Any]:
    class_info = parse_problem_class(class_name)
    return {
        "class_name": class_name,
        "crop_detected": class_info.crop_detected,
        "problem_type": class_info.problem_type,
        "diagnosis": class_info.diagnosis,
        "confidence": round(float(probability) * 100, 2),
    }


def unknown_response(message: str, validation: dict[str, Any]) -> dict[str, Any]:
    return {
        "crop_detected": "Unknown",
        "problem_type": "Unknown",
        "diagnosis": message,
        "confidence": 0,
        "top3_predictions": [],
        "confidence_status": "invalid_image",
        "image_validation_score": validation["score"],
        "show_treatment": False,
    }


if __name__ == "__main__":
    main()
