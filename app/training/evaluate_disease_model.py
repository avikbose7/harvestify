from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from disease_training_common import class_names_from_indices, read_class_indices, write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate an exported crop disease Keras model.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--output-dir", default=Path("artifacts/disease_evaluation"), type=Path)
    parser.add_argument("--image-size", type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_indices = read_class_indices(args.class_indices)
    class_names = class_names_from_indices(class_indices)
    image_size = args.image_size or image_size_from_config(args.preprocessing_config) or 300
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.test_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    if args.preprocessing_config:
        dataset = apply_preprocessing(tf, dataset, args.preprocessing_config)
    model = tf.keras.models.load_model(args.model_path)
    metrics = evaluate(model, dataset, class_names)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.output_dir / "test_metrics.json", metrics)
    write_csv(args.output_dir / "per_class_accuracy.csv", metrics["per_class_accuracy"])
    write_csv(args.output_dir / "confusion_matrix.csv", confusion_matrix_rows(metrics["confusion_matrix"], class_names))
    write_csv(args.output_dir / "common_confusions.csv", metrics["common_confusions"])
    print(f"Accuracy: {metrics['accuracy']}")
    print(f"Macro F1: {metrics['macro_f1']}")
    print(f"Top-3 accuracy: {metrics['top3_accuracy']}")


def apply_preprocessing(tf, dataset, preprocessing_config_path: Path):
    with preprocessing_config_path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)
    if config.get("preprocessing_inside_model", False):
        return dataset
    preprocessing_name = config.get("preprocessing_function")
    if not preprocessing_name:
        return dataset
    module = getattr(tf.keras.applications, preprocessing_name)
    return dataset.map(lambda images, labels: (module.preprocess_input(images), labels))


def image_size_from_config(preprocessing_config_path: Path | None) -> int | None:
    if not preprocessing_config_path:
        return None
    with preprocessing_config_path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)
    image_size = config.get("image_size")
    if isinstance(image_size, list) and image_size:
        return int(image_size[0])
    return None


def evaluate(model, dataset, class_names: list[str]) -> dict:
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
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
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
    }


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict]:
    rows = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        rows.append(
            {
                "class_name": class_name,
                "correct": correct,
                "total": total,
                "accuracy": round(correct / total, 6) if total else 0.0,
            }
        )
    return rows


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 25) -> list[dict]:
    rows = []
    for true_index, row in enumerate(matrix):
        for predicted_index, count in enumerate(row):
            if true_index != predicted_index and count > 0:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[predicted_index],
                        "count": int(count),
                        "focus_pair": is_focus_pair(class_names[true_index], class_names[predicted_index]),
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def is_focus_pair(true_class: str, predicted_class: str) -> bool:
    pair_text = f"{true_class} {predicted_class}".lower()
    focus_terms = [
        ("gray_leaf_spot", "northern_leaf_blight"),
        ("common_rust", "leaf_spot"),
        ("grape___esca", "grape"),
        ("healthy", "early"),
    ]
    return any(left in pair_text and right in pair_text for left, right in focus_terms)


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


if __name__ == "__main__":
    main()
