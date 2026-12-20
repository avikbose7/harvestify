from __future__ import annotations

import argparse
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import safe_open_rgb, sha256_file, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, supported_class_report


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a stratified 70/15/15 Harvestify problem dataset split.")
    parser.add_argument(
        "--dataset-dir",
        "--input-dir",
        dest="dataset_dir",
        required=True,
        type=Path,
        help="Clean class-folder dataset. --input-dir is kept as a compatibility alias.",
    )
    parser.add_argument("--output-dir", required=True, type=Path, help="Output folder with train/val/test.")
    parser.add_argument("--train-ratio", default=0.70, type=float)
    parser.add_argument("--val-ratio", default=0.15, type=float)
    parser.add_argument("--test-ratio", default=0.15, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    validate_ratios(args.train_ratio, args.val_ratio, args.test_ratio)
    if not args.dataset_dir.exists():
        raise FileNotFoundError(
            f"Clean dataset folder was not found: {args.dataset_dir}. "
            "Run dataset_merge.py first, then dataset_cleaning.py."
        )
    rng = random.Random(args.seed)

    split_rows: list[dict[str, Any]] = []
    split_counts: dict[str, Counter[str]] = {"train": Counter(), "validation": Counter(), "test": Counter()}
    class_names = sorted(path.name for path in args.dataset_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {args.dataset_dir}")

    if not args.dry_run:
        create_split_class_dirs(args.output_dir, class_names)

    for class_name in class_names:
        groups = duplicate_groups(args.dataset_dir / class_name)
        rng.shuffle(groups)
        targets = split_targets(sum(len(group) for group in groups), args.train_ratio, args.val_ratio)
        assigned = {"train": 0, "validation": 0, "test": 0}

        for group in groups:
            split_name = choose_split(assigned, targets)
            assigned[split_name] += len(group)
            split_counts[split_name][class_name] += len(group)
            for image_path in group:
                destination = args.output_dir / split_name / class_name / image_path.name
                split_rows.append(
                    {
                        "source_path": str(image_path),
                        "split": split_name,
                        "class_name": class_name,
                        "destination_path": str(destination),
                    }
                )
                if not args.dry_run:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(image_path, destination)

    class_indices = {class_name: index for index, class_name in enumerate(sorted(class_names))}
    if not args.dry_run:
        write_json(args.output_dir / "class_indices.json", class_indices)

    summary = {
        "dataset_dir": str(args.dataset_dir),
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "ratios": {"train": args.train_ratio, "validation": args.val_ratio, "test": args.test_ratio},
        "class_schema": supported_class_report(class_names),
        "class_indices": class_indices,
        "split_counts": {split: dict(counts) for split, counts in split_counts.items()},
        "total_images": len(split_rows),
    }
    write_json(args.output_dir / "split_summary.json", summary)
    print_summary(summary)


def validate_ratios(train: float, val: float, test: float) -> None:
    total = train + val + test
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Split ratios must sum to 1.0. Current sum: {total}")


def duplicate_groups(class_dir: Path) -> list[list[Path]]:
    by_hash: dict[str, list[Path]] = defaultdict(list)
    for path in sorted(class_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if safe_open_rgb(path) is None:
            continue
        by_hash[sha256_file(path)].append(path)
    return list(by_hash.values())


def split_targets(total: int, train_ratio: float, val_ratio: float) -> dict[str, int]:
    train_count = int(round(total * train_ratio))
    val_count = int(round(total * val_ratio))
    test_count = max(0, total - train_count - val_count)
    return {"train": train_count, "validation": val_count, "test": test_count}


def choose_split(assigned: dict[str, int], targets: dict[str, int]) -> str:
    deficits = {split: targets[split] - assigned[split] for split in ["train", "validation", "test"]}
    return max(deficits, key=lambda split: (deficits[split], split == "train"))


def create_split_class_dirs(output_dir: Path, class_names: list[str]) -> None:
    """Keep TensorFlow class names stable even when a tiny class has 0 images in a split."""

    for split_name in ["train", "validation", "test"]:
        for class_name in class_names:
            (output_dir / split_name / class_name).mkdir(parents=True, exist_ok=True)


def print_summary(summary: dict[str, Any]) -> None:
    print("Total images:", summary["total_images"])
    for split_name, counts in summary["split_counts"].items():
        print(f"\n{split_name}:")
        for class_name, count in sorted(counts.items()):
            print(f"  {class_name}: {count}")


if __name__ == "__main__":
    main()
