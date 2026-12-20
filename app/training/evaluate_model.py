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
