from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass(frozen=True)
class ImageRecord:
    path: Path
    class_name: str
    sha256: str
    average_hash: str
    width: int
    height: int
    blur_score: float


def iter_image_paths(dataset_dir: Path) -> Iterable[Path]:
    for path in sorted(dataset_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def class_name_for_path(dataset_dir: Path, path: Path) -> str:
    return path.relative_to(dataset_dir).parts[0]


def safe_open_rgb(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            return image.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError):
        return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as image_file:
        for chunk in iter(lambda: image_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def average_hash(image: Image.Image, hash_size: int = 16) -> str:
    gray = image.convert("L").resize((hash_size, hash_size))
    pixels = np.asarray(gray, dtype=np.float32)
    bits = pixels > float(np.mean(pixels))
    packed = 0
    for bit in bits.flatten():
        packed = (packed << 1) | int(bit)
    return f"{packed:0{hash_size * hash_size // 4}x}"


def perceptual_hash(image: Image.Image, hash_size: int = 8, highfreq_factor: int = 4) -> str:
    """Compute a pHash without external dependencies.

    The implementation follows the standard pHash idea: resize, run a 2D DCT,
    keep the low-frequency block, and threshold against the median.
    """

    size = hash_size * highfreq_factor
    pixels = np.asarray(image.convert("L").resize((size, size)), dtype=np.float32)
    dct_rows = dct_1d(pixels)
    dct_values = dct_1d(dct_rows.T).T
    low_freq = dct_values[:hash_size, :hash_size]
    flattened = low_freq.flatten()
    median = float(np.median(flattened[1:])) if flattened.size > 1 else float(np.median(flattened))
    bits = flattened > median
    packed = 0
    for bit in bits:
        packed = (packed << 1) | int(bit)
    return f"{packed:0{hash_size * hash_size // 4}x}"


def dct_1d(values: np.ndarray) -> np.ndarray:
    n = values.shape[0]
    result = np.zeros_like(values, dtype=np.float32)
    factor = np.pi / (2.0 * n)
    scale_zero = np.sqrt(1.0 / n)
    scale_other = np.sqrt(2.0 / n)
    indices = np.arange(n, dtype=np.float32)
    for k in range(n):
      scale = scale_zero if k == 0 else scale_other
      basis = np.cos((2.0 * indices + 1.0) * k * factor)
      result[k] = scale * np.sum(values * basis[:, None], axis=0)
    return result


def hamming_distance_hex(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def laplacian_variance(image: Image.Image) -> float:
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    center = gray[1:-1, 1:-1]
    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - (4 * center)
    )
    return float(np.var(laplacian))


def scan_dataset(dataset_dir: Path, blur_threshold: float) -> tuple[list[ImageRecord], list[dict[str, Any]]]:
    records: list[ImageRecord] = []
    bad_files: list[dict[str, Any]] = []
    for path in iter_image_paths(dataset_dir):
        image = safe_open_rgb(path)
        if image is None:
            bad_files.append({"path": str(path), "reason": "corrupted_or_unreadable"})
            continue
        records.append(
            ImageRecord(
                path=path,
                class_name=class_name_for_path(dataset_dir, path),
                sha256=sha256_file(path),
                average_hash=average_hash(image),
                width=image.width,
                height=image.height,
                blur_score=laplacian_variance(image),
            )
        )
    return records, bad_files


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output_file:
        json.dump(data, output_file, indent=2, sort_keys=True)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def read_class_indices(path: Path) -> dict[str, int]:
    with path.open("r", encoding="utf-8") as class_file:
        data = json.load(class_file)
    return {str(class_name): int(index) for class_name, index in data.items()}


def class_names_from_indices(class_indices: dict[str, int]) -> list[str]:
    index_to_name = {index: class_name for class_name, index in class_indices.items()}
    return [index_to_name[index] for index in sorted(index_to_name)]
