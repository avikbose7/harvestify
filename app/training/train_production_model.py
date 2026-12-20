from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.utils.class_weight import compute_class_weight

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train production Harvestify disease model with EfficientNetV2-B3.")
    parser.add_argument("--split-dir", required=True, type=Path, help="Folder containing train/validation/test.")
    parser.add_argument("--output-dir", default=Path("artifacts/production_disease_model"), type=Path)
    parser.add_argument("--epochs", default=35, type=int)
    parser.add_argument("--fine-tune-epochs", default=25, type=int)
    parser.add_argument("--batch-size", default=24, type=int)
    parser.add_argument("--learning-rate", default=3e-4, type=float)
    parser.add_argument("--fine-tune-learning-rate", default=3e-5, type=float)
    parser.add_argument("--weight-decay", default=1e-4, type=float)
    parser.add_argument("--label-smoothing", default=0.05, type=float)
    parser.add_argument("--dropout", default=0.35, type=float)
    parser.add_argument("--clipnorm", default=1.0, type=float)
    parser.add_argument("--patience", default=8, type=int)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--mixed-precision", action="store_true")
    parser.add_argument("--use-clahe", action="store_true")
    parser.add_argument("--mixup-probability", default=0.35, type=float)
    parser.add_argument("--cutmix-probability", default=0.35, type=float)
    parser.add_argument(
        "--resume-fine-tune",
        action="store_true",
        help="Skip frozen training and resume fine-tuning from the saved fine-tuned or frozen checkpoint.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    train_dir = args.split_dir / "train"
    validation_dir = validation_path(args.split_dir)
    test_dir = args.split_dir / "test"
    validate_split_dataset(train_dir, validation_dir, test_dir)

    import tensorflow as tf

    if args.mixed_precision:
        tf.keras.mixed_precision.set_global_policy("mixed_float16")

    tf.keras.utils.set_random_seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = args.output_dir / "tensorboard"
    final_dir = args.output_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)

    class_names = sorted(path.name for path in train_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {train_dir}")

    num_classes = len(class_names)
    train_ds, val_ds, test_ds = build_datasets(tf, train_dir, validation_dir, test_dir, class_names, args)
    class_weights = build_class_weights(train_dir, class_names)

    frozen_checkpoint = args.output_dir / "efficientnetv2b3_frozen_best.keras"
    fine_tuned_checkpoint = args.output_dir / "efficientnetv2b3_fine_tuned_best.keras"
    frozen_history_data: dict[str, Any] = {}

    if args.resume_fine_tune:
        resume_checkpoint = fine_tuned_checkpoint if fine_tuned_checkpoint.exists() else frozen_checkpoint
        if not resume_checkpoint.exists():
            raise FileNotFoundError(
                "No checkpoint was found to resume fine-tuning. Expected one of:\n"
                f"  - {fine_tuned_checkpoint}\n"
                f"  - {frozen_checkpoint}\n"
                "Run the frozen training stage first or rerun without --resume-fine-tune."
            )
        print(f"Resuming fine-tuning from checkpoint: {resume_checkpoint}")
        model = tf.keras.models.load_model(resume_checkpoint, compile=False)
    else:
        model = build_model(tf, num_classes, args.dropout)
        compile_model(tf, model, args.learning_rate, args.weight_decay, args.clipnorm, args.label_smoothing)
        frozen_history = model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=args.epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, frozen_checkpoint, logs_dir / "frozen", args.patience),
        )
        frozen_history_data = frozen_history.history
        model = tf.keras.models.load_model(frozen_checkpoint, compile=False)

    set_backbone_trainable(model, True)
    compile_model(tf, model, args.fine_tune_learning_rate, args.weight_decay, args.clipnorm, args.label_smoothing)
    fine_history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.fine_tune_epochs,
        class_weight=class_weights,
        callbacks=callbacks(tf, fine_tuned_checkpoint, logs_dir / "fine_tune", args.patience),
    )

    best_model = tf.keras.models.load_model(fine_tuned_checkpoint, compile=False)
    final_model_path = final_dir / "best_model.keras"
    best_model.save(final_model_path)
    class_indices = {class_name: index for index, class_name in enumerate(class_names)}
    preprocessing_config = {
        "image_size": [224, 224],
        "color_mode": "rgb",
        "input_pixel_range": "0_255",
        "preprocessing_inside_model": True,
        "preprocessing_function": "efficientnet_v2",
        "model_name": "EfficientNetV2B3",
        "confidence_thresholds": {"high": 0.85, "minimum_final_prediction": 0.80, "top3": 0.60},
        "temperature": 1.0,
        "augmentation_used_for_training": [
            "random_rotation",
            "horizontal_flip",
            "vertical_flip",
            "random_zoom",
            "random_crop",
            "brightness_adjustment",
            "contrast_adjustment",
            "hue_saturation_adjustment",
            "gaussian_noise",
            "gaussian_blur",
            "motion_blur",
            "random_shadow",
            "random_perspective",
            "clahe_optional",
            "cutmix",
            "mixup",
        ],
    }
    write_json(final_dir / "class_indices.json", class_indices)
    write_json(final_dir / "preprocessing_config.json", preprocessing_config)
    write_json(
        final_dir / "training_history.json",
        {"frozen": frozen_history_data, "fine_tune": fine_history.history, "resume_fine_tune": args.resume_fine_tune},
    )

    metrics = evaluate(best_model, test_ds, class_names)
    write_json(final_dir / "test_metrics.json", metrics)
    write_csv(final_dir / "per_class_accuracy.csv", metrics["per_class_accuracy"])
    write_csv(final_dir / "confusion_matrix.csv", confusion_matrix_rows(metrics["confusion_matrix"], class_names))
    write_csv(final_dir / "classification_report.csv", classification_report_rows(metrics["classification_report"]))
    print(json.dumps({"final_model": str(final_model_path), "test_accuracy": metrics["accuracy"], "top3": metrics["top3_accuracy"]}, indent=2))


def validation_path(split_dir: Path) -> Path:
    validation_dir = split_dir / "validation"
    return validation_dir if validation_dir.exists() else split_dir / "val"


def validate_split_dataset(train_dir: Path, validation_dir: Path, test_dir: Path) -> None:
    missing = [str(path) for path in (train_dir, validation_dir, test_dir) if not path.exists()]
    if missing:
        joined = "\n  - ".join(missing)
        raise FileNotFoundError(
            "The split dataset is not ready. Missing folder(s):\n"
            f"  - {joined}\n"
            "Run dataset_merge.py, dataset_cleaning.py, and dataset_split.py before training."
        )


def build_datasets(tf: Any, train_dir: Path, validation_dir: Path, test_dir: Path, class_names: list[str], args: argparse.Namespace):
    common = {
        "image_size": (224, 224),
        "batch_size": args.batch_size,
        "label_mode": "int",
        "class_names": class_names,
    }
    train_raw = tf.keras.utils.image_dataset_from_directory(train_dir, shuffle=True, seed=args.seed, **common)
    val_raw = tf.keras.utils.image_dataset_from_directory(validation_dir, shuffle=False, **common)
    test_raw = tf.keras.utils.image_dataset_from_directory(test_dir, shuffle=False, **common)

    num_classes = len(class_names)
    augmenter = build_augmenter(tf)
    train_ds = train_raw.map(
        lambda images, labels: prepare_training_batch(tf, images, labels, num_classes, args, augmenter),
        num_parallel_calls=tf.data.AUTOTUNE,
    )
    val_ds = val_raw.map(lambda images, labels: prepare_eval_batch(tf, images, labels, num_classes), num_parallel_calls=tf.data.AUTOTUNE)
    test_ds = test_raw.map(lambda images, labels: prepare_eval_batch(tf, images, labels, num_classes), num_parallel_calls=tf.data.AUTOTUNE)
    return train_ds.prefetch(tf.data.AUTOTUNE), val_ds.prefetch(tf.data.AUTOTUNE), test_ds.prefetch(tf.data.AUTOTUNE)


def prepare_eval_batch(tf: Any, images: Any, labels: Any, num_classes: int):
    return tf.cast(images, tf.float32), tf.one_hot(labels, depth=num_classes)


def prepare_training_batch(tf: Any, images: Any, labels: Any, num_classes: int, args: argparse.Namespace, augmenter: Any):
    images = tf.cast(images, tf.float32)
    labels = tf.one_hot(labels, depth=num_classes)
    images = advanced_augment(tf, images, args, augmenter)
    images, labels = maybe_mixup(tf, images, labels, args.mixup_probability)
    images, labels = maybe_cutmix(tf, images, labels, args.cutmix_probability)
    return tf.clip_by_value(images, 0.0, 255.0), labels


def build_augmenter(tf: Any):
    layers: list[Any] = [
        tf.keras.layers.RandomRotation(0.08),
        tf.keras.layers.RandomZoom(0.12),
        tf.keras.layers.RandomContrast(0.18),
    ]
    if hasattr(tf.keras.layers, "RandomBrightness"):
        layers.append(tf.keras.layers.RandomBrightness(0.15, value_range=(0.0, 255.0)))
    return tf.keras.Sequential(layers, name="training_augmentation")


def advanced_augment(tf: Any, images: Any, args: argparse.Namespace, augmenter: Any):
    images = tf.image.random_flip_left_right(images)
    images = tf.image.random_flip_up_down(images)
    images = augmenter(images, training=True)
    images = tf.map_fn(lambda image: color_jitter(tf, image), images, fn_output_signature=tf.float32)
    images = random_perspective(tf, images)
    images = random_shadow(tf, images)
    images = random_blur(tf, images)
    images = random_motion_blur(tf, images)
    images = add_gaussian_noise(tf, images)
    if args.use_clahe:
        images = apply_clahe(tf, images)
    return images


def color_jitter(tf: Any, image: Any):
    image = tf.image.random_hue(image / 255.0, 0.025)
    image = tf.image.random_saturation(image, 0.86, 1.16)
    return tf.clip_by_value(image * 255.0, 0.0, 255.0)


def add_gaussian_noise(tf: Any, images: Any):
    return tf.cond(
        tf.random.uniform(()) < 0.28,
        lambda: images + tf.random.normal(tf.shape(images), mean=0.0, stddev=5.5),
        lambda: images,
    )


def random_blur(tf: Any, images: Any):
    return tf.cond(
        tf.random.uniform(()) < 0.22,
        lambda: tf.nn.avg_pool2d(images, ksize=3, strides=1, padding="SAME"),
        lambda: images,
    )


def random_motion_blur(tf: Any, images: Any):
    def blur():
        kernel = tf.reshape(tf.ones([5], dtype=tf.float32) / 5.0, [1, 5, 1, 1])
        kernel = tf.tile(kernel, [1, 1, 3, 1])
        return tf.nn.depthwise_conv2d(images, kernel, strides=[1, 1, 1, 1], padding="SAME")

    return tf.cond(tf.random.uniform(()) < 0.18, blur, lambda: images)


def random_shadow(tf: Any, images: Any):
    def shadow_one(image):
        height = tf.shape(image)[0]
        width = tf.shape(image)[1]
        x = tf.range(width, dtype=tf.float32)[None, :]
        y = tf.range(height, dtype=tf.float32)[:, None]
        slope = tf.random.uniform([], -1.2, 1.2)
        intercept = tf.random.uniform([], 0.2 * tf.cast(width, tf.float32), 0.8 * tf.cast(width, tf.float32))
        mask = tf.cast(x + slope * y > intercept, tf.float32)[..., None]
        darkness = tf.random.uniform([], 0.68, 0.88)
        return image * (mask * darkness + (1.0 - mask))

    return tf.cond(
        tf.random.uniform(()) < 0.25,
        lambda: tf.map_fn(shadow_one, images, fn_output_signature=tf.float32),
        lambda: images,
    )


def random_perspective(tf: Any, images: Any):
    batch = tf.shape(images)[0]
    transforms = tf.concat(
        [
            tf.ones([batch, 1]),
            tf.random.uniform([batch, 1], -0.035, 0.035),
            tf.random.uniform([batch, 1], -6.0, 6.0),
            tf.random.uniform([batch, 1], -0.035, 0.035),
            tf.ones([batch, 1]),
            tf.random.uniform([batch, 1], -6.0, 6.0),
            tf.random.uniform([batch, 1], -0.0005, 0.0005),
            tf.random.uniform([batch, 1], -0.0005, 0.0005),
        ],
        axis=1,
    )
    return tf.cond(
        tf.random.uniform(()) < 0.22,
        lambda: tf.raw_ops.ImageProjectiveTransformV3(
            images=images,
            transforms=transforms,
            output_shape=tf.constant([224, 224], dtype=tf.int32),
            interpolation="BILINEAR",
            fill_mode="REFLECT",
            fill_value=0.0,
        ),
        lambda: images,
    )


def apply_clahe(tf: Any, images: Any):
    def clahe_numpy(batch):
        try:
            import cv2
        except Exception:
            return batch.astype(np.float32)
        output = []
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        for image in batch.astype(np.uint8):
            lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
            lab[:, :, 0] = clahe.apply(lab[:, :, 0])
            output.append(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))
        return np.asarray(output, dtype=np.float32)

    enhanced = tf.numpy_function(clahe_numpy, [images], tf.float32)
    enhanced.set_shape(images.shape)
    return enhanced


def maybe_mixup(tf: Any, images: Any, labels: Any, probability: float):
    def mix():
        batch = tf.shape(images)[0]
        indices = tf.random.shuffle(tf.range(batch))
        lam = tf.random.uniform([batch, 1, 1, 1], 0.35, 0.85)
        label_lam = tf.reshape(lam[:, 0, 0, 0], [batch, 1])
        return images * lam + tf.gather(images, indices) * (1.0 - lam), labels * label_lam + tf.gather(labels, indices) * (1.0 - label_lam)

    return tf.cond(tf.random.uniform(()) < probability, mix, lambda: (images, labels))


def maybe_cutmix(tf: Any, images: Any, labels: Any, probability: float):
    def cutmix():
        batch = tf.shape(images)[0]
        indices = tf.random.shuffle(tf.range(batch))
        shuffled_images = tf.gather(images, indices)
        shuffled_labels = tf.gather(labels, indices)
        lam = tf.random.uniform([], 0.35, 0.75)
        cut_ratio = tf.sqrt(1.0 - lam)
        cut_w = tf.cast(224.0 * cut_ratio, tf.int32)
        cut_h = tf.cast(224.0 * cut_ratio, tf.int32)
        cx = tf.random.uniform([], 0, 224, dtype=tf.int32)
        cy = tf.random.uniform([], 0, 224, dtype=tf.int32)
        x1 = tf.clip_by_value(cx - cut_w // 2, 0, 224)
        x2 = tf.clip_by_value(cx + cut_w // 2, 0, 224)
        y1 = tf.clip_by_value(cy - cut_h // 2, 0, 224)
        y2 = tf.clip_by_value(cy + cut_h // 2, 0, 224)
        yy, xx = tf.meshgrid(tf.range(224), tf.range(224), indexing="ij")
        box = tf.cast((xx >= x1) & (xx < x2) & (yy >= y1) & (yy < y2), tf.float32)[None, ..., None]
        mixed_images = images * (1.0 - box) + shuffled_images * box
        box_area = tf.cast((x2 - x1) * (y2 - y1), tf.float32) / float(224 * 224)
        mixed_labels = labels * (1.0 - box_area) + shuffled_labels * box_area
        return mixed_images, mixed_labels

    return tf.cond(tf.random.uniform(()) < probability, cutmix, lambda: (images, labels))


def build_model(tf: Any, num_classes: int, dropout: float):
    inputs = tf.keras.Input(shape=(224, 224, 3), name="image")
    backbone = tf.keras.applications.EfficientNetV2B3(
        include_top=False,
        weights="imagenet",
        input_tensor=inputs,
        include_preprocessing=True,
    )
    backbone.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D(name="global_average_pooling")(backbone.output)
    x = tf.keras.layers.Dropout(dropout, name="classifier_dropout")(x)
    outputs = tf.keras.layers.Dense(num_classes, activation="softmax", dtype="float32", name="problem_probabilities")(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs, name="harvestify_efficientnetv2b3")


def set_backbone_trainable(model: Any, trainable: bool) -> None:
    for layer in model.layers:
        layer.trainable = trainable


def compile_model(tf: Any, model: Any, learning_rate: float, weight_decay: float, clipnorm: float, label_smoothing: float) -> None:
    optimizer = tf.keras.optimizers.AdamW(learning_rate=learning_rate, weight_decay=weight_decay, clipnorm=clipnorm)
    model.compile(
        optimizer=optimizer,
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=label_smoothing),
        metrics=[
            tf.keras.metrics.CategoricalAccuracy(name="accuracy"),
            tf.keras.metrics.TopKCategoricalAccuracy(k=3, name="top3_accuracy"),
        ],
    )


def callbacks(tf: Any, checkpoint_path: Path, log_dir: Path, patience: int) -> list[Any]:
    callback_list = [
        tf.keras.callbacks.EarlyStopping(monitor="val_accuracy", mode="max", patience=patience, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.35, patience=max(2, patience // 2), min_lr=1e-7),
        tf.keras.callbacks.ModelCheckpoint(checkpoint_path, monitor="val_accuracy", mode="max", save_best_only=True),
    ]
    try:
        callback_list.append(tf.keras.callbacks.TensorBoard(log_dir=str(log_dir), histogram_freq=1))
    except Exception as exc:
        print(f"TensorBoard callback disabled: {exc}")
    return callback_list


def build_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        labels.extend([index] * len([path for path in (train_dir / class_name).iterdir() if path.is_file()]))
    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=np.asarray(labels))
    return {index: float(weight) for index, weight in enumerate(weights)}


def evaluate(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(np.argmax(labels.numpy(), axis=1).tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "precision_macro": round(float(precision_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "recall_macro": round(float(recall_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "top1_accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "classification_report": classification_report(y_true_array, y_pred, target_names=class_names, output_dict=True, zero_division=0),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy(matrix, class_names),
    }


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict[str, Any]]:
    rows = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        rows.append({"class_name": class_name, "correct": correct, "total": total, "accuracy": round(correct / total, 6) if total else 0.0})
    return rows


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [{"true_class": class_names[row_index], **{class_names[col_index]: value for col_index, value in enumerate(row)}} for row_index, row in enumerate(matrix)]


def classification_report_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for label, values in report.items():
        if isinstance(values, dict):
            rows.append({"label": label, **values})
    return rows


if __name__ == "__main__":
    main()
