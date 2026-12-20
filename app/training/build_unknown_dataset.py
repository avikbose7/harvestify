from __future__ import annotations

import argparse
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import IMAGE_EXTENSIONS, sha256_file, write_csv, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, canonical_class_name, parse_problem_class


UNKNOWN_SOURCE_ALIASES = {
    "non_leaf": "Unknown___Non_leaf",
    "nonleaf": "Unknown___Non_leaf",
    "human": "Unknown___Human",
    "people": "Unknown___Human",
    "person": "Unknown___Human",
    "animal": "Unknown___Animal",
    "animals": "Unknown___Animal",
    "vehicle": "Unknown___Vehicle",
    "vehicles": "Unknown___Vehicle",
    "building": "Unknown___Building",
    "buildings": "Unknown___Building",
    "food": "Unknown___Food",
    "foods": "Unknown___Food",
    "object": "Unknown___Random_object",
    "objects": "Unknown___Random_object",
    "random_object": "Unknown___Random_object",
    "random_objects": "Unknown___Random_object",
    "multiple_objects": "Unknown___Multiple_unclear_objects",
    "multiple_unclear_objects": "Unknown___Multiple_unclear_objects",
    "unsupported_crop": "Unknown___Unsupported_crop",
    "unsupported_crops": "Unknown___Unsupported_crop",
    "blurry": "Unknown___Blurry_image",
    "blurry_image": "Unknown___Blurry_image",
    "dark": "Unknown___Dark_image",
    "dark_image": "Unknown___Dark_image",
    "overexposed": "Unknown___Overexposed_image",
    "overexposed_image": "Unknown___Overexposed_image",
    "unclear": "Unknown___Unclear_image",
    "unclear_image": "Unknown___Unclear_image",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build Harvestify Unknown classes from negative image folders. "
            "Use this before dataset_merge.py so train/validation/test include non-leaf and unsupported images."
        )
    )
    parser.add_argument(
        "--source",
        action="append",
        required=True,
        help=(
            "Negative source in ClassOrAlias=C:\\path format. "
            "Examples: human=C:\\datasets\\human, vehicle=C:\\datasets\\vehicles, "
            "Unknown___Unsupported_crop=C:\\datasets\\hibiscus."
        ),
    )
    parser.add_argument("--output-dir", required=True, type=Path, help="Output class-folder dataset.")
    parser.add_argument("--max-images-per-class", default=0, type=int, help="0 keeps every image.")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sources = parse_sources(args.source)
    if not args.dry_run:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    copied_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()
    class_counts: Counter[str] = Counter()

    for class_name, source_dir in sources:
        if not source_dir.exists():
            skipped_rows.append({"source_class": class_name, "source_dir": str(source_dir), "reason": "source_missing"})
            continue

        for image_path in iter_images(source_dir):
            digest = sha256_file(image_path)
            if digest in seen_hashes:
                skipped_rows.append(row(class_name, image_path, "duplicate_image"))
                continue
            if args.max_images_per_class > 0 and class_counts[class_name] >= args.max_images_per_class:
                skipped_rows.append(row(class_name, image_path, "class_limit_reached"))
                continue

            seen_hashes.add(digest)
            class_counts[class_name] += 1
            destination = args.output_dir / class_name / normalized_filename(image_path, digest)
            copied_rows.append(
                {
                    "source_class": class_name,
                    "source_path": str(image_path),
                    "destination_path": str(destination),
                    "sha256": digest,
                }
            )
            if not args.dry_run:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(image_path, destination)

    summary = {
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "sources": [{"class_name": class_name, "path": str(path)} for class_name, path in sources],
        "copied_images": len(copied_rows),
        "skipped_images": len(skipped_rows),
        "class_counts": dict(sorted(class_counts.items())),
        "next_step": "Pass this output folder into dataset_merge.py as one of the --source inputs.",
    }
    write_json(args.output_dir / "unknown_dataset_summary.json", summary)
    write_csv(args.output_dir / "unknown_images.csv", copied_rows)
    write_csv(args.output_dir / "unknown_skipped_images.csv", skipped_rows)

    print(f"Unknown images prepared: {len(copied_rows)}")
    print(f"Skipped images: {len(skipped_rows)}")
    for class_name, count in sorted(class_counts.items()):
        print(f"{class_name}: {count}")


def parse_sources(raw_sources: list[str]) -> list[tuple[str, Path]]:
    parsed: list[tuple[str, Path]] = []
    for raw_source in raw_sources:
        if "=" not in raw_source:
            raise ValueError(f"Source must use ClassOrAlias=Path format: {raw_source}")
        raw_class, raw_path = raw_source.split("=", 1)
        class_name = resolve_unknown_class(raw_class)
        parsed.append((class_name, Path(raw_path.strip())))
    return parsed


def resolve_unknown_class(raw_class: str) -> str:
    key = raw_class.strip()
    alias_key = key.lower().replace("-", "_").replace(" ", "_")
    class_name = canonical_class_name(UNKNOWN_SOURCE_ALIASES.get(alias_key, key))
    if class_name not in SUPPORTED_PROBLEM_CLASSES:
        raise ValueError(f"Unsupported Harvestify class: {raw_class}")
    class_info = parse_problem_class(class_name)
    if class_info.problem_type != "Unknown":
        raise ValueError(f"Class must be an Unknown class, got: {class_name}")
    return class_name


def iter_images(source_dir: Path):
    for path in sorted(source_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def normalized_filename(path: Path, digest: str) -> str:
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in path.stem)[:80]
    return f"{safe_stem}_{digest[:12]}{path.suffix.lower()}"


def row(class_name: str, path: Path, reason: str) -> dict[str, str]:
    return {"source_class": class_name, "source_path": str(path), "reason": reason}


if __name__ == "__main__":
    main()
