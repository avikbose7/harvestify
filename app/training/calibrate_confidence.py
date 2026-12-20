from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import class_names_from_indices, read_class_indices, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Calibrate Harvestify model confidence with temperature scaling.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", required=True, type=Path)
    parser.add_argument("--val-dir", required=True, type=Path)
    parser.add_argument("--output-config", type=Path)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--min-temperature", default=0.6, type=float)
    parser.add_argument("--max-temperature", default=5.0, type=float)
    parser.add_argument("--steps", default=90, type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    config = read_json(args.preprocessing_config)
    image_size = int(config.get("image_size", [224, 224])[0])
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.val_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    dataset = apply_preprocessing(tf, dataset, config).prefetch(tf.data.AUTOTUNE)
    model = tf.keras.models.load_model(args.model_path, compile=False)
    y_true, probabilities = collect_predictions(model, dataset)
    temperatures = np.linspace(args.min_temperature, args.max_temperature, args.steps)
    scores = [
        {
            "temperature": float(temperature),
            "negative_log_likelihood": negative_log_likelihood(y_true, apply_temperature(probabilities, temperature)),
        }
        for temperature in temperatures
    ]
    best = min(scores, key=lambda item: item["negative_log_likelihood"])
    calibrated = dict(config)
    calibrated["temperature"] = round(float(best["temperature"]), 6)
    calibrated["calibration"] = {
        "method": "temperature_scaling_grid_search",
        "validation_samples": int(len(y_true)),
        "best_negative_log_likelihood": round(float(best["negative_log_likelihood"]), 8),
        "class_count": len(class_names),
    }
    output_config = args.output_config or args.preprocessing_config
    write_json(output_config, calibrated)
    write_json(output_config.with_name("calibration_report.json"), {"scores": scores, "best": best})
    print(f"Best temperature: {best['temperature']:.4f}")
    print(f"Updated preprocessing config: {output_config}")


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        return json.load(input_file)


def apply_preprocessing(tf: Any, dataset: Any, config: dict[str, Any]) -> Any:
    if config.get("preprocessing_inside_model", False):
        return dataset
    preprocessing_name = config.get("preprocessing_function")
    if preprocessing_name:
        module = getattr(tf.keras.applications, preprocessing_name)
        return dataset.map(lambda images, labels: (module.preprocess_input(images), labels), num_parallel_calls=tf.data.AUTOTUNE)
    if config.get("input_pixel_range") == "0_1":
        return dataset.map(lambda images, labels: (images / 255.0, labels), num_parallel_calls=tf.data.AUTOTUNE)
    return dataset


def collect_predictions(model: Any, dataset: Any) -> tuple[np.ndarray, np.ndarray]:
    labels: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, batch_labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        labels.extend(batch_labels.numpy().tolist())
    return np.asarray(labels, dtype=np.int64), normalize(np.asarray(probabilities, dtype=np.float64))


def apply_temperature(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(normalize(probabilities), 1e-8, 1.0))
    logits = logits / max(temperature, 1e-6)
    logits -= np.max(logits, axis=1, keepdims=True)
    exp_values = np.exp(logits)
    return exp_values / np.sum(exp_values, axis=1, keepdims=True)


def normalize(probabilities: np.ndarray) -> np.ndarray:
    values = np.clip(probabilities, 0.0, None)
    totals = np.sum(values, axis=1, keepdims=True)
    totals[totals <= 0] = 1.0
    return values / totals


def negative_log_likelihood(y_true: np.ndarray, probabilities: np.ndarray) -> float:
    selected = probabilities[np.arange(len(y_true)), y_true]
    return float(-np.mean(np.log(np.clip(selected, 1e-8, 1.0))))


if __name__ == "__main__":
    main()
