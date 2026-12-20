from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.utils.class_weight import compute_class_weight

from disease_training_common import write_csv, write_json


MODEL_BUILDERS = {
    "EfficientNetB0": {
        "factory": "EfficientNetB0",
        "module": "efficientnet",
        "default_size": 224,
    },
    "EfficientNetB3": {
        "factory": "EfficientNetB3",
        "module": "efficientnet",
        "default_size": 300,
    },
    "MobileNetV3": {
        "factory": "MobileNetV3Large",
        "module": "mobilenet_v3",
        "default_size": 224,
    },
    "ResNet50": {
        "factory": "ResNet50",
        "module": "resnet50",
        "default_size": 224,
    },
    "DenseNet121": {
        "factory": "DenseNet121",
        "module": "densenet",
        "default_size": 224,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train and compare crop disease transfer-learning models.")
    parser.add_argument("--split-dir", required=True, type=Path, help="Directory containing train/val/test folders.")
    parser.add_argument("--output-dir", default=Path("artifacts/disease_training"), type=Path)
    parser.add_argument("--models", nargs="+", default=list(MODEL_BUILDERS))
    parser.add_argument("--epochs", default=25, type=int)
    parser.add_argument("--fine-tune-epochs", default=15, type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--learning-rate", default=1e-3, type=float)
    parser.add_argument("--fine-tune-learning-rate", default=1e-5, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--patience", default=6, type=int)
    parser.add_argument("--fine-tune-at-ratio", default=0.70, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    tf.keras.utils.set_random_seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    train_dir = args.split_dir / "train"
    val_dir = args.split_dir / "val"
    test_dir = args.split_dir / "test"
    class_names = sorted(path.name for path in train_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {train_dir}")

    results: list[dict[str, Any]] = []
    for model_name in args.models:
        if model_name not in MODEL_BUILDERS:
            raise ValueError(f"Unsupported model: {model_name}")
        print(f"\nTraining {model_name}")
        image_size = MODEL_BUILDERS[model_name]["default_size"]
        datasets = make_datasets(tf, train_dir, val_dir, test_dir, image_size, args.batch_size, args.seed, model_name)
        class_weights = build_class_weights(train_dir, class_names)
        model_output_dir = args.output_dir / model_name
        model_output_dir.mkdir(parents=True, exist_ok=True)

        model = build_model(tf, model_name, image_size, len(class_names))
        compile_model(tf, model, args.learning_rate)
        checkpoint_path = model_output_dir / "initial_best.keras"
        history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, checkpoint_path, args.patience),
        )

        model = tf.keras.models.load_model(checkpoint_path)
        fine_tune_model(model, args.fine_tune_at_ratio)
        compile_model(tf, model, args.fine_tune_learning_rate)
        fine_tuned_path = model_output_dir / "fine_tuned_best.keras"
        fine_history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.fine_tune_epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, fine_tuned_path, args.patience),
        )

        model = tf.keras.models.load_model(fine_tuned_path)
        val_metrics = evaluate_dataset(model, datasets["val_eval"], class_names)
        result = {
            "model_name": model_name,
            "image_size": image_size,
            "model_path": str(fine_tuned_path),
            "val_accuracy": val_metrics["accuracy"],
            "val_macro_f1": val_metrics["macro_f1"],
            "val_top3_accuracy": val_metrics["top3_accuracy"],
            "initial_history": history.history,
            "fine_tune_history": fine_history.history,
        }
        results.append(result)
        write_json(model_output_dir / "validation_metrics.json", val_metrics)
        print(json.dumps(result, indent=2, default=str))

    best = max(results, key=lambda item: (item["val_macro_f1"], item["val_accuracy"]))
    best_model_name = best["model_name"]
    best_image_size = int(best["image_size"])
    print(f"\nBest model: {best_model_name}")

    best_model = tf.keras.models.load_model(best["model_path"])
    final_dir = args.output_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    final_model_path = final_dir / "best_model.keras"
    best_model.save(final_model_path)

    class_indices = {class_name: index for index, class_name in enumerate(class_names)}
    write_json(final_dir / "class_indices.json", class_indices)
    write_json(
        final_dir / "preprocessing_config.json",
        {
            "image_size": [best_image_size, best_image_size],
            "color_mode": "rgb",
            "input_pixel_range": "0_255",
            "preprocessing_inside_model": False,
            "preprocessing_function": MODEL_BUILDERS[best_model_name]["module"],
            "model_name": best_model_name,
            "augmentation_used_for_training": [
                "rotation",
                "horizontal_flip",
                "brightness",
                "contrast",
                "zoom",
                "slight_shift",
                "slight_blur",
            ],
        },
    )

    final_datasets = make_datasets(tf, train_dir, val_dir, test_dir, best_image_size, args.batch_size, args.seed, best_model_name)
    test_metrics = evaluate_dataset(best_model, final_datasets["test_eval"], class_names)
    write_json(final_dir / "test_metrics.json", test_metrics)
    write_csv(final_dir / "per_class_accuracy.csv", test_metrics["per_class_accuracy"])
    write_csv(final_dir / "confusion_matrix.csv", confusion_matrix_rows(test_metrics["confusion_matrix"], class_names))
    write_json(args.output_dir / "training_summary.json", {"models": results, "best_model": best, "test": test_metrics})
    print(f"Saved final model artifacts to {final_dir}")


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
        )
    )
    val = val_raw.map(lambda images, labels: (preprocess(images), labels))
    test = test_raw.map(lambda images, labels: (preprocess(images), labels))
    return {
        "train": train.prefetch(tf.data.AUTOTUNE),
        "val": val.prefetch(tf.data.AUTOTUNE),
        "test": test.prefetch(tf.data.AUTOTUNE),
        "val_eval": val,
        "test_eval": test,
    }


def build_augmentation(tf: Any) -> Any:
    layers = [
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.08),
        tf.keras.layers.RandomZoom(0.12),
        tf.keras.layers.RandomTranslation(0.06, 0.06),
        tf.keras.layers.RandomContrast(0.12),
    ]
    if hasattr(tf.keras.layers, "RandomBrightness"):
        layers.append(tf.keras.layers.RandomBrightness(0.12))
    return tf.keras.Sequential(layers, name="realistic_leaf_augmentation")


def random_blur(tf: Any, images: Any) -> Any:
    return tf.cond(
        tf.random.uniform(()) < 0.18,
        lambda: tf.nn.avg_pool2d(images, ksize=3, strides=1, padding="SAME"),
        lambda: images,
    )


def build_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        labels.extend([index] * len(list((train_dir / class_name).glob("*"))))
    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=np.asarray(labels))
    return {index: float(weight) for index, weight in enumerate(weights)}


def build_model(tf: Any, model_name: str, image_size: int, num_classes: int) -> Any:
    config = MODEL_BUILDERS[model_name]
    applications = tf.keras.applications
    module = getattr(applications, config["module"])
    factory = getattr(module, config["factory"])

    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    base_model = factory(include_top=False, weights="imagenet", input_tensor=inputs)
    base_model.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D(name="global_average_pooling")(base_model.output)
    x = tf.keras.layers.Dropout(0.35, name="classifier_dropout")(x)
    outputs = tf.keras.layers.Dense(num_classes, activation="softmax", name="disease_probabilities")(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs, name=f"{model_name}_disease_classifier")


def preprocessing_function(tf: Any, model_name: str) -> Any:
    module = getattr(tf.keras.applications, MODEL_BUILDERS[model_name]["module"])
    return module.preprocess_input


def compile_model(tf: Any, model: Any, learning_rate: float) -> None:
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=[
            "accuracy",
            tf.keras.metrics.SparseTopKCategoricalAccuracy(k=3, name="top3_accuracy"),
        ],
    )


def callbacks(tf: Any, checkpoint_path: Path, patience: int) -> list[Any]:
    return [
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=patience, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.3, patience=max(2, patience // 2), min_lr=1e-7),
        tf.keras.callbacks.ModelCheckpoint(checkpoint_path, monitor="val_loss", save_best_only=True),
    ]


def fine_tune_model(model: Any, fine_tune_at_ratio: float) -> None:
    fine_tune_at = int(len(model.layers) * fine_tune_at_ratio)
    for index, layer in enumerate(model.layers):
        if layer.name in {"image", "global_average_pooling", "classifier_dropout", "disease_probabilities"}:
            continue
        if layer.__class__.__name__ == "BatchNormalization":
            layer.trainable = False
            continue
        layer.trainable = index >= fine_tune_at


def evaluate_dataset(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(labels.numpy().tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    report = classification_report(y_true_array, y_pred, target_names=class_names, output_dict=True, zero_division=0)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    per_class_accuracy = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        per_class_accuracy.append(
            {
                "class_name": class_name,
                "correct": correct,
                "total": total,
                "accuracy": round(correct / total, 6) if total else 0.0,
            }
        )
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "classification_report": report,
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy,
        "common_confusions": common_confusions(matrix, class_names),
    }


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 20) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for true_index, row in enumerate(matrix):
        for pred_index, count in enumerate(row):
            if true_index != pred_index and count > 0:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[pred_index],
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
