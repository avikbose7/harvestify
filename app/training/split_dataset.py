from __future__ import annotations

import argparse
import shutil
from collections import Counter
from pathlib import Path

from sklearn.model_selection import train_test_split

from disease_training_common import ImageRecord, scan_dataset, write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create stratified train/val/test disease dataset splits.")
    parser.add_argument("--dataset-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--blur-threshold", default=35.0, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--train-size", default=0.70, type=float)
    parser.add_argument("--val-size", default=0.15, type=float)
    parser.add_argument("--test-size", default=0.15, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if round(args.train_size + args.val_size + args.test_size, 6) != 1.0:
        raise ValueError("train-size + val-size + test-size must equal 1.0")

    records, corrupted = scan_dataset(args.dataset_dir.resolve(), args.blur_threshold)
    clean_records = remove_bad_and_duplicate_records(records, args.blur_threshold)
    labels = [record.class_name for record in clean_records]
    label_counts = Counter(labels)
    too_small = [label for label, count in label_counts.items() if count < 3]
    if too_small:
        raise ValueError(
            "Every class needs at least 3 clean non-duplicate images for 70/15/15 split. "
            f"Too small: {', '.join(sorted(too_small))}"
        )

    train_records, temp_records = train_test_split(
        clean_records,
        train_size=args.train_size,
        random_state=args.seed,
        stratify=labels,
    )
    temp_labels = [record.class_name for record in temp_records]
    validation_fraction_of_temp = args.val_size / (args.val_size + args.test_size)
    val_records, test_records = train_test_split(
        temp_records,
        train_size=validation_fraction_of_temp,
        random_state=args.seed,
        stratify=temp_labels,
    )

    output_dir = args.output_dir.resolve()
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")

    copy_split("train", train_records, args.dataset_dir.resolve(), output_dir)
    copy_split("val", val_records, args.dataset_dir.resolve(), output_dir)
    copy_split("test", test_records, args.dataset_dir.resolve(), output_dir)
    write_manifest(output_dir, train_records, val_records, test_records, corrupted)

    print("Dataset split complete.")
    print(f"Train: {len(train_records)}")
    print(f"Validation: {len(val_records)}")
    print(f"Test: {len(test_records)}")
    print(f"Split directory: {output_dir}")


def remove_bad_and_duplicate_records(records: list[ImageRecord], blur_threshold: float) -> list[ImageRecord]:
    clean_records: list[ImageRecord] = []
    seen_hashes: set[str] = set()
    for record in records:
        if record.blur_score < blur_threshold:
            continue
        if record.sha256 in seen_hashes:
            continue
        seen_hashes.add(record.sha256)
        clean_records.append(record)
    return clean_records


def copy_split(name: str, records: list[ImageRecord], dataset_dir: Path, output_dir: Path) -> None:
    for record in records:
        relative = record.path.relative_to(dataset_dir)
        target = output_dir / name / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(record.path, target)


def write_manifest(
    output_dir: Path,
    train_records: list[ImageRecord],
    val_records: list[ImageRecord],
    test_records: list[ImageRecord],
    corrupted: list[dict],
) -> None:
    rows = []
    for split_name, records in {
        "train": train_records,
        "val": val_records,
        "test": test_records,
    }.items():
        rows.extend(
            {
                "split": split_name,
                "class_name": record.class_name,
                "source_path": str(record.path),
                "sha256": record.sha256,
                "blur_score": round(record.blur_score, 4),
                "width": record.width,
                "height": record.height,
            }
            for record in records
        )
    write_csv(output_dir / "split_manifest.csv", rows)
    write_json(
        output_dir / "split_summary.json",
        {
            "train_count": len(train_records),
            "val_count": len(val_records),
            "test_count": len(test_records),
            "corrupted_skipped": corrupted,
            "note": "Exact duplicate hashes and blurry images were skipped before splitting.",
        },
    )


if __name__ == "__main__":
    main()
