from __future__ import annotations

import argparse
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from disease_training_common import (
    hamming_distance_hex,
    scan_dataset,
    write_csv,
    write_json,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit a crop disease image dataset.")
    parser.add_argument("--dataset-dir", required=True, type=Path, help="Folder containing class subfolders.")
    parser.add_argument("--output-dir", default=Path("artifacts/dataset_audit"), type=Path)
    parser.add_argument("--blur-threshold", default=35.0, type=float)
    parser.add_argument("--near-duplicate-hamming", default=10, type=int)
    parser.add_argument("--apply-quarantine", action="store_true", help="Move corrupted, blurry, and duplicate files.")
    parser.add_argument("--quarantine-dir", default=Path("artifacts/quarantine"), type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset_dir = args.dataset_dir.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    records, corrupted = scan_dataset(dataset_dir, args.blur_threshold)
    class_counts = Counter(record.class_name for record in records)
    blurry = [
        {
            "path": str(record.path),
            "class_name": record.class_name,
            "blur_score": round(record.blur_score, 4),
        }
        for record in records
        if record.blur_score < args.blur_threshold
    ]

    exact_hashes: dict[str, list] = defaultdict(list)
    for record in records:
        exact_hashes[record.sha256].append(record)
    exact_duplicates = [
        {
            "sha256": sha256,
            "paths": [str(record.path) for record in duplicate_records],
            "classes": sorted({record.class_name for record in duplicate_records}),
        }
        for sha256, duplicate_records in exact_hashes.items()
        if len(duplicate_records) > 1
    ]

    near_duplicates: list[dict[str, str | int]] = []
    sorted_records = sorted(records, key=lambda record: record.average_hash)
    for index, record in enumerate(sorted_records):
        for other in sorted_records[index + 1 : index + 40]:
            distance = hamming_distance_hex(record.average_hash, other.average_hash)
            if distance <= args.near_duplicate_hamming:
                near_duplicates.append(
                    {
                        "path_a": str(record.path),
                        "class_a": record.class_name,
                        "path_b": str(other.path),
                        "class_b": other.class_name,
                        "hamming_distance": distance,
                        "possible_mislabel": record.class_name != other.class_name,
                    }
                )

    imbalance = {}
    if class_counts:
        max_count = max(class_counts.values())
        min_count = min(class_counts.values())
        imbalance = {
            "max_class_count": max_count,
            "min_class_count": min_count,
            "max_to_min_ratio": round(max_count / max(1, min_count), 3),
        }

    audit_summary = {
        "dataset_dir": str(dataset_dir),
        "valid_image_count": len(records),
        "class_count": len(class_counts),
        "image_count_per_class": dict(sorted(class_counts.items())),
        "corrupted_count": len(corrupted),
        "blurry_count": len(blurry),
        "exact_duplicate_group_count": len(exact_duplicates),
        "near_duplicate_pair_count": len(near_duplicates),
        "class_imbalance": imbalance,
        "notes": [
            "Review possible_mislabel rows where near duplicates appear in different classes.",
            "Do not train until corrupted files and exact duplicates are removed or quarantined.",
            "If max_to_min_ratio is above 2, enable class weights during training.",
        ],
    }

    write_json(output_dir / "dataset_audit.json", audit_summary)
    write_csv(
        output_dir / "class_counts.csv",
        [{"class_name": class_name, "count": count} for class_name, count in sorted(class_counts.items())],
    )
    write_csv(output_dir / "corrupted_images.csv", corrupted)
    write_csv(output_dir / "blurry_images.csv", blurry)
    write_json(output_dir / "exact_duplicates.json", exact_duplicates)
    write_csv(output_dir / "near_duplicates.csv", near_duplicates)

    if args.apply_quarantine:
        quarantine_files(corrupted, blurry, exact_duplicates, args.quarantine_dir.resolve(), dataset_dir)

    print("Dataset audit complete.")
    print(f"Valid images: {len(records)}")
    print(f"Classes: {len(class_counts)}")
    for class_name, count in sorted(class_counts.items()):
        print(f"{class_name}: {count}")
    print(f"Audit files written to: {output_dir}")


def quarantine_files(
    corrupted: list[dict],
    blurry: list[dict],
    exact_duplicates: list[dict],
    quarantine_dir: Path,
    dataset_dir: Path,
) -> None:
    paths_to_move: set[Path] = {Path(item["path"]) for item in corrupted}
    paths_to_move.update(Path(item["path"]) for item in blurry)
    for duplicate_group in exact_duplicates:
        # Keep the first copy, quarantine the rest.
        for duplicate_path in duplicate_group["paths"][1:]:
            paths_to_move.add(Path(duplicate_path))

    for path in sorted(paths_to_move):
        if not path.exists():
            continue
        relative = path.relative_to(dataset_dir)
        target = quarantine_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))


if __name__ == "__main__":
    main()
