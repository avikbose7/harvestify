from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import IMAGE_EXTENSIONS, sha256_file, write_csv, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, canonical_class_name, supported_class_report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge multiple public plant disease datasets into one class layout.")
    parser.add_argument(
        "--source",
        action="append",
        required=True,
        help="Dataset source in the form Name=C:\\path\\to\\dataset. Repeat for PlantVillage, PlantDoc, FieldPlant, etc.",
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--class-map", type=Path, help="Optional JSON mapping raw class names to Harvestify class names.")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    class_map = read_class_map(args.class_map)
    sources = parse_sources(args.source)
    if not args.dry_run:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    merged_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    seen_output_names: set[str] = set()

    for source_name, source_dir in sources:
        if not source_dir.exists():
            skipped_rows.append({"source": source_name, "path": str(source_dir), "reason": "source_missing"})
            continue

        for image_path in iter_source_images(source_dir):
            raw_class = image_path.parent.name
            canonical = canonical_class_name(class_map.get(raw_class, raw_class))
            if canonical not in SUPPORTED_PROBLEM_CLASSES:
                skipped_rows.append(
                    {
                        "source": source_name,
                        "path": str(image_path),
                        "raw_class": raw_class,
                        "canonical_class": canonical,
                        "reason": "unsupported_or_unmapped_class",
                    }
                )
                continue

            digest = sha256_file(image_path)
            output_name = unique_name(source_name, image_path, digest, seen_output_names)
            destination = args.output_dir / canonical / output_name
            counts[canonical] += 1
            merged_rows.append(
                {
                    "source": source_name,
                    "source_path": str(image_path),
                    "raw_class": raw_class,
                    "canonical_class": canonical,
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
        "sources": [{"name": name, "path": str(path)} for name, path in sources],
        "merged_images": len(merged_rows),
        "skipped_images": len(skipped_rows),
        "class_counts": dict(sorted(counts.items())),
        "class_schema": supported_class_report(list(counts.keys())),
        "next_step": "Run dataset_cleaning.py on this merged dataset.",
    }
    write_json(args.output_dir / "merge_summary.json", summary)
    write_csv(args.output_dir / "merged_images.csv", merged_rows)
    write_csv(args.output_dir / "skipped_images.csv", skipped_rows)
    print(f"Merged images: {len(merged_rows)}")
    print(f"Skipped images: {len(skipped_rows)}")
    for class_name, count in sorted(counts.items()):
        print(f"{class_name}: {count}")
    if not merged_rows:
        reasons = Counter(str(row.get("reason", "unknown")) for row in skipped_rows)
        reason_text = ", ".join(f"{reason}={count}" for reason, count in sorted(reasons.items())) or "none"
        raise SystemExit(
            "No images were merged. Check that each --source path exists and contains image files inside class folders. "
            f"Skipped reason counts: {reason_text}. "
            f"Details were written to {args.output_dir / 'skipped_images.csv'}."
        )


def parse_sources(raw_sources: list[str]) -> list[tuple[str, Path]]:
    parsed: list[tuple[str, Path]] = []
    for raw_source in raw_sources:
        if "=" not in raw_source:
            raise ValueError(f"Source must use Name=Path format: {raw_source}")
        name, path = raw_source.split("=", 1)
        parsed.append((name.strip(), Path(path.strip())))
    return parsed


def read_class_map(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    with path.open("r", encoding="utf-8") as map_file:
        data = json.load(map_file)
    if not isinstance(data, dict):
        raise ValueError("Class map must be a JSON object.")
    return {str(key): str(value) for key, value in data.items()}


def iter_source_images(source_dir: Path):
    for path in sorted(source_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def unique_name(source_name: str, image_path: Path, digest: str, used_names: set[str]) -> str:
    safe_source = "".join(char if char.isalnum() else "_" for char in source_name)[:30]
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in image_path.stem)[:80]
    name = f"{safe_source}_{safe_stem}_{digest[:12]}{image_path.suffix.lower()}"
    counter = 1
    while name in used_names:
        name = f"{safe_source}_{safe_stem}_{digest[:12]}_{counter}{image_path.suffix.lower()}"
        counter += 1
    used_names.add(name)
    return name


if __name__ == "__main__":
    main()
