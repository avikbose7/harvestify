from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.utils.class_weight import compute_class_weight

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import write_csv, write_json
from utils.problem_taxonomy import supported_class_report


MODEL_BUILDERS = {
    "EfficientNetB0": {"factory": "EfficientNetB0", "module": "efficientnet", "size": 224},
    "EfficientNetB3": {"factory": "EfficientNetB3", "module": "efficientnet", "size": 300},
    "MobileNetV3Large": {"factory": "MobileNetV3Large", "module": "mobilenet_v3", "size": 224},
    "DenseNet121": {"factory": "DenseNet121", "module": "densenet", "size": 224},
    "ResNet50": {"factory": "ResNet50", "module": "resnet50", "size": 224},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train Harvestify crop problem detection models.")
    parser.add_argument("--split-dir", required=True, type=Path, help="Dataset with train/val/test folders.")
    parser.add_argument("--output-dir", default=Path("artifacts/problem_training"), type=Path)
    parser.add_argument("--models", nargs="+", default=list(MODEL_BUILDERS))
    parser.add_argument("--epochs", default=25, type=int)
    parser.add_argument("--fine-tune-epochs", default=15, type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--learning-rate", default=1e-3, type=float)
    parser.add_argument("--fine-tune-learning-rate", default=1e-5, type=float)
    parser.add_argument("--label-smoothing", default=0.05, type=float)
    parser.add_argument("--dropout", default=0.35, type=float)
    parser.add_argument("--patience", default=6, type=int)
    parser.add_argument("--fine-tune-at-ratio", default=0.70, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--mixed-precision", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    if args.mixed_precision:
        tf.keras.mixed_precision.set_global_policy("mixed_float16")

    tf.keras.utils.set_random_seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    train_dir = args.split_dir / "train"
    val_dir = args.split_dir / "validation"
    if not val_dir.exists():
        val_dir = args.split_dir / "val"
    test_dir = args.split_dir / "test"
    class_names = sorted(path.name for path in train_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {train_dir}")

    comparison: list[dict[str, Any]] = []
    for model_name in args.models:
        if model_name not in MODEL_BUILDERS:
            raise ValueError(f"Unsupported model name: {model_name}")

        print(f"\nTraining {model_name}")
        image_size = int(MODEL_BUILDERS[model_name]["size"])
        datasets = make_datasets(tf, train_dir, val_dir, test_dir, image_size, args.batch_size, args.seed, model_name)
        class_weights = build_class_weights(train_dir, class_names)
        model_dir = args.output_dir / model_name
        model_dir.mkdir(parents=True, exist_ok=True)

        model = build_model(tf, model_name, image_size, len(class_names), args.dropout)
        compile_model(tf, model, args.learning_rate, len(class_names), args.label_smoothing)
        initial_path = model_dir / "initial_best.keras"
        initial_history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, initial_path, args.patience),
        )

        model = tf.keras.models.load_model(initial_path, compile=False)
        fine_tune_model(model, args.fine_tune_at_ratio)
        compile_model(tf, model, args.fine_tune_learning_rate, len(class_names), args.label_smoothing)
        fine_tuned_path = model_dir / "fine_tuned_best.keras"
        fine_history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.fine_tune_epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, fine_tuned_path, args.patience),
        )

        model = tf.keras.models.load_model(fine_tuned_path, compile=False)
        val_metrics = evaluate_dataset(model, datasets["val_eval"], class_names)
        write_json(model_dir / "validation_metrics.json", val_metrics)
        write_json(
            model_dir / "training_history.json",
            {"initial": initial_history.history, "fine_tune": fine_history.history},
        )
        comparison.append(
            {
                "model_name": model_name,
                "image_size": image_size,
                "model_path": str(fine_tuned_path),
                "val_accuracy": val_metrics["accuracy"],
                "val_macro_f1": val_metrics["macro_f1"],
                "val_top3_accuracy": val_metrics["top3_accuracy"],
            }
        )
        print(json.dumps(comparison[-1], indent=2))

    best = max(comparison, key=lambda item: (item["val_macro_f1"], item["val_accuracy"], item["val_top3_accuracy"]))
    best_model = tf.keras.models.load_model(best["model_path"], compile=False)
    final_dir = args.output_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    final_model_path = final_dir / "best_model.keras"
    best_model.save(final_model_path)

    class_indices = {class_name: index for index, class_name in enumerate(class_names)}
    preprocessing_config = {
        "image_size": [int(best["image_size"]), int(best["image_size"])],
        "color_mode": "rgb",
        "input_pixel_range": "0_255",
        "preprocessing_inside_model": False,
        "preprocessing_function": MODEL_BUILDERS[best["model_name"]]["module"],
        "model_name": best["model_name"],
        "label_schema": "Harvestify crop problem detection v1",
        "problem_categories": ["Disease", "Pest", "Healthy", "Unknown"],
        "confidence_thresholds": {"high": 0.85, "warning": 0.70, "top3": 0.60},
        "temperature": 1.0,
        "augmentation_used_for_training": [
            "horizontal_flip",
            "rotation",
            "brightness",
            "contrast",
            "zoom",
            "random_crop_effect",
            "slight_shift",
            "slight_blur",
        ],
    }
    write_json(final_dir / "class_indices.json", class_indices)
    write_json(final_dir / "preprocessing_config.json", preprocessing_config)

    final_datasets = make_datasets(
        tf,
        train_dir,
        val_dir,
        test_dir,
        int(best["image_size"]),
        args.batch_size,
        args.seed,
        best["model_name"],
    )
    test_metrics = evaluate_dataset(best_model, final_datasets["test_eval"], class_names)
    write_json(final_dir / "test_metrics.json", test_metrics)
    write_csv(final_dir / "per_class_accuracy.csv", test_metrics["per_class_accuracy"])
    write_csv(final_dir / "confusion_matrix.csv", confusion_matrix_rows(test_metrics["confusion_matrix"], class_names))
    write_json(
        args.output_dir / "training_summary.json",
        {
            "class_schema": supported_class_report(class_names),
            "model_comparison": comparison,
            "best_model": best,
            "test_metrics": test_metrics,
        },
    )
    print(f"\nBest model: {best['model_name']}")
    print(f"Saved final artifacts to {final_dir}")


def make_datasets(
    tf: Any,
    train_dir: Path,
    val_dir: Path,
    test_dir: Path,
    image_size: int,
    batch_size: int,
    seed: int,
    model_name: str,
) -> dict[str, Any]:
    common = {
        "image_size": (image_size, image_size),
        "batch_size": batch_size,
        "label_mode": "int",
    }
    train_raw = tf.keras.utils.image_dataset_from_directory(train_dir, shuffle=True, seed=seed, **common)
    val_raw = tf.keras.utils.image_dataset_from_directory(val_dir, shuffle=False, **common)
    test_raw = tf.keras.utils.image_dataset_from_directory(test_dir, shuffle=False, **common)
    augmentation = build_augmentation(tf)
    preprocess = preprocessing_function(tf, model_name)
    train = train_raw.map(
        lambda images, labels: (
            preprocess(random_blur(tf, augmentation(images, training=True))),
            labels,
        ),
        num_parallel_calls=tf.data.AUTOTUNE,
    )
    val = val_raw.map(lambda images, labels: (preprocess(images), labels), num_parallel_calls=tf.data.AUTOTUNE)
    test = test_raw.map(lambda images, labels: (preprocess(images), labels), num_parallel_calls=tf.data.AUTOTUNE)
    return {
        "train": train.prefetch(tf.data.AUTOTUNE),
        "val": val.prefetch(tf.data.AUTOTUNE),
        "test": test.prefetch(tf.data.AUTOTUNE),
        "val_eval": val.prefetch(tf.data.AUTOTUNE),
        "test_eval": test.prefetch(tf.data.AUTOTUNE),
    }


def build_augmentation(tf: Any) -> Any:
    layers = [
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.08),
        tf.keras.layers.RandomZoom(height_factor=(-0.10, 0.14), width_factor=(-0.10, 0.14)),
        tf.keras.layers.RandomTranslation(0.06, 0.06),
        tf.keras.layers.RandomContrast(0.12),
    ]
    if hasattr(tf.keras.layers, "RandomBrightness"):
        layers.append(tf.keras.layers.RandomBrightness(0.12))
    return tf.keras.Sequential(layers, name="realistic_field_augmentation")


def random_blur(tf: Any, images: Any) -> Any:
    return tf.cond(
        tf.random.uniform(()) < 0.16,
        lambda: tf.nn.avg_pool2d(images, ksize=3, strides=1, padding="SAME"),
        lambda: images,
    )


def build_model(tf: Any, model_name: str, image_size: int, num_classes: int, dropout: float) -> Any:
    config = MODEL_BUILDERS[model_name]
    factory = getattr(tf.keras.applications, config["factory"])
    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    base_model = factory(include_top=False, weights="imagenet", input_tensor=inputs)
    base_model.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D(name="global_average_pooling")(base_model.output)
    x = tf.keras.layers.Dropout(dropout, name="classifier_dropout")(x)
    outputs = tf.keras.layers.Dense(
        num_classes,
        activation="softmax",
        dtype="float32",
        name="problem_probabilities",
    )(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs, name=f"{model_name}_crop_problem_detector")


def preprocessing_function(tf: Any, model_name: str) -> Any:
    module = getattr(tf.keras.applications, MODEL_BUILDERS[model_name]["module"])
    return module.preprocess_input


def compile_model(tf: Any, model: Any, learning_rate: float, num_classes: int, label_smoothing: float) -> None:
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss=sparse_label_smoothing_loss(tf, num_classes, label_smoothing),
        metrics=["accuracy", tf.keras.metrics.SparseTopKCategoricalAccuracy(k=3, name="top3_accuracy")],
    )


def sparse_label_smoothing_loss(tf: Any, num_classes: int, smoothing: float):
    if smoothing <= 0:
        return tf.keras.losses.SparseCategoricalCrossentropy()

    def loss(y_true, y_pred):
        labels = tf.one_hot(tf.cast(y_true, tf.int32), depth=num_classes)
        labels = labels * (1.0 - smoothing) + (smoothing / float(num_classes))
        return tf.keras.losses.categorical_crossentropy(labels, y_pred)

    return loss


def callbacks(tf: Any, checkpoint_path: Path, patience: int) -> list[Any]:
    return [
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=patience, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.3, patience=max(2, patience // 2), min_lr=1e-7),
        tf.keras.callbacks.ModelCheckpoint(checkpoint_path, monitor="val_loss", save_best_only=True),
    ]


def fine_tune_model(model: Any, fine_tune_at_ratio: float) -> None:
    fine_tune_at = int(len(model.layers) * fine_tune_at_ratio)
    for index, layer in enumerate(model.layers):
        if layer.name in {"image", "global_average_pooling", "classifier_dropout", "problem_probabilities"}:
            continue
        if layer.__class__.__name__ == "BatchNormalization":
            layer.trainable = False
        else:
            layer.trainable = index >= fine_tune_at


def build_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        labels.extend([index] * len([path for path in (train_dir / class_name).iterdir() if path.is_file()]))
    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=np.asarray(labels))
    return {index: float(weight) for index, weight in enumerate(weights)}


def evaluate_dataset(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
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


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict[str, Any]]:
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
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


if __name__ == "__main__":
    main()
