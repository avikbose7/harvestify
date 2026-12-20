from __future__ import annotations

import argparse
import sys
from pathlib import Path

from evaluate_disease_model import apply_preprocessing, evaluate, image_size_from_config
from disease_training_common import class_names_from_indices, read_class_indices


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fail if exported model accuracy is below production gates.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--image-size", type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--min-accuracy", default=0.90, type=float)
    parser.add_argument("--min-macro-f1", default=0.90, type=float)
    parser.add_argument("--min-top3-accuracy", default=0.97, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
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
    print(metrics)
    failures = []
    if metrics["accuracy"] < args.min_accuracy:
        failures.append(f"accuracy {metrics['accuracy']} < {args.min_accuracy}")
    if metrics["macro_f1"] < args.min_macro_f1:
        failures.append(f"macro_f1 {metrics['macro_f1']} < {args.min_macro_f1}")
    if metrics["top3_accuracy"] < args.min_top3_accuracy:
        failures.append(f"top3_accuracy {metrics['top3_accuracy']} < {args.min_top3_accuracy}")
    if failures:
        print("FAILED: " + "; ".join(failures))
        sys.exit(1)
    print("Model accuracy gates passed.")


if __name__ == "__main__":
    main()
