from __future__ import annotations

import argparse
import csv
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import (
    average_hash,
    hamming_distance_hex,
    laplacian_variance,
    perceptual_hash,
    safe_open_rgb,
    sha256_file,
    write_json,
)
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, canonical_class_name, supported_class_report


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean and normalize a Harvestify crop problem image dataset.")
    parser.add_argument(
        "--source-dir",
        "--input-dir",
        dest="source_dir",
        required=True,
        type=Path,
        help="Raw class-folder dataset. --input-dir is kept as a compatibility alias.",
    )
    parser.add_argument("--output-dir", required=True, type=Path, help="Clean copied dataset output.")
    parser.add_argument("--reports-dir", default=Path("artifacts/problem_dataset_cleaning"), type=Path)
    parser.add_argument("--blur-threshold", default=45.0, type=float)
    parser.add_argument("--min-images-warning", default=300, type=int)
    parser.add_argument("--target-size", default=224, type=int)
    parser.add_argument("--max-images-per-class", default=0, type=int, help="0 keeps every accepted image.")
    parser.add_argument("--phash-distance-threshold", default=4, type=int)
    parser.add_argument("--route-blurry-to-unknown", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.source_dir.exists():
        raise FileNotFoundError(f"Dataset folder not found: {args.source_dir}")

    args.reports_dir.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    seen_hashes: dict[str, Path] = {}
    seen_phashes: list[tuple[str, Path]] = []
    copied_counts: Counter[str] = Counter()
    rejected_rows: list[dict[str, Any]] = []
    accepted_rows: list[dict[str, Any]] = []
    near_hashes: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for image_path in iter_images(args.source_dir):
        raw_class = image_path.parent.name
        canonical_class = canonical_class_name(raw_class)
        if canonical_class not in SUPPORTED_PROBLEM_CLASSES:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "unsupported_class_name"))
            continue

        image = safe_open_rgb(image_path)
        if image is None:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "corrupted_or_unreadable"))
            continue

        file_hash = sha256_file(image_path)
        if file_hash in seen_hashes:
            rejected_rows.append(
                row(image_path, raw_class, canonical_class, "exact_duplicate", duplicate_of=str(seen_hashes[file_hash]))
            )
            continue
        seen_hashes[file_hash] = image_path

        phash = perceptual_hash(image)
        near_duplicate = next(
            (
                existing
                for existing_hash, existing in seen_phashes
                if hamming_distance_hex(phash, existing_hash) <= args.phash_distance_threshold
            ),
            None,
        )
        if near_duplicate is not None:
            rejected_rows.append(
                row(image_path, raw_class, canonical_class, "perceptual_duplicate", duplicate_of=str(near_duplicate))
            )
            continue
        seen_phashes.append((phash, image_path))

        blur_score = laplacian_variance(image)
        target_class = canonical_class
        if blur_score < args.blur_threshold and canonical_class != "Unknown___Blurry_image":
            if args.route_blurry_to_unknown:
                target_class = "Unknown___Blurry_image"
            else:
                rejected_rows.append(row(image_path, raw_class, canonical_class, "too_blurry", blur_score=blur_score))
                continue

        if args.max_images_per_class > 0 and copied_counts[target_class] >= args.max_images_per_class:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "class_balance_limit_reached"))
            continue

        destination = args.output_dir / target_class / normalized_filename(image_path, file_hash)
        copied_counts[target_class] += 1
        accepted_rows.append(
            {
                "source_path": str(image_path),
                "target_class": target_class,
                "sha256": file_hash,
                "average_hash": average_hash(image),
                "perceptual_hash": phash,
                "width": image.width,
                "height": image.height,
                "blur_score": round(blur_score, 4),
            }
        )
        near_hashes[target_class].append({"path": str(image_path), "average_hash": accepted_rows[-1]["average_hash"]})

        if not args.dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            resized = image.resize((args.target_size, args.target_size))
            resized.save(destination, quality=95)

    low_count_classes = [
        {"class_name": class_name, "count": copied_counts.get(class_name, 0)}
        for class_name in SUPPORTED_PROBLEM_CLASSES
        if copied_counts.get(class_name, 0) < args.min_images_warning
    ]
    summary = {
        "source_dir": str(args.source_dir),
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "accepted_images": len(accepted_rows),
        "rejected_images": len(rejected_rows),
        "target_size": [args.target_size, args.target_size],
        "phash_distance_threshold": args.phash_distance_threshold,
        "max_images_per_class": args.max_images_per_class,
        "class_counts": dict(sorted(copied_counts.items())),
        "low_count_classes": low_count_classes,
        "class_schema": supported_class_report(list(copied_counts.keys())),
        "notes": [
            "Wrong labels and subtle symptom confusion require human review; see accepted_images.csv.",
            "Add real field images for pest and unknown classes before final training.",
            "Classes below 300 images are flagged because they are likely to underperform.",
        ],
    }
    write_json(args.reports_dir / "cleaning_summary.json", summary)
    write_csv(args.reports_dir / "accepted_images.csv", accepted_rows)
    write_csv(args.reports_dir / "rejected_images.csv", rejected_rows)
    write_csv(args.reports_dir / "low_count_classes.csv", low_count_classes)
    print_counts(summary)


def iter_images(dataset_dir: Path):
    for path in sorted(dataset_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def normalized_filename(path: Path, file_hash: str) -> str:
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in path.stem)[:80]
    return f"{safe_stem}_{file_hash[:12]}{path.suffix.lower()}"


def row(path: Path, raw_class: str, canonical_class: str, reason: str, **extra: Any) -> dict[str, Any]:
    return {
        "path": str(path),
        "raw_class": raw_class,
        "canonical_class": canonical_class,
        "reason": reason,
        **extra,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: list[str] = []
    for item in rows:
        for key in item:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_counts(summary: dict[str, Any]) -> None:
    print("Accepted images:", summary["accepted_images"])
    print("Rejected images:", summary["rejected_images"])
    print("Image count per class:")
    for class_name, count in summary["class_counts"].items():
        print(f"  {class_name}: {count}")
    if summary["low_count_classes"]:
        print("\nClasses with fewer than the required image count:")
        for item in summary["low_count_classes"]:
            print(f"  {item['class_name']}: {item['count']}")


if __name__ == "__main__":
    main()
