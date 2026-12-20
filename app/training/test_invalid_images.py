from __future__ import annotations

import argparse
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import load_settings
from utils.image_validation import validate_image_bytes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test backend image validation rejection cases.")
    parser.add_argument("--output-dir", default=Path("artifacts/invalid_image_tests"), type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    settings = load_settings()
    cases = {
        "blank_white.jpg": Image.new("RGB", (512, 512), "white"),
        "dark.jpg": Image.new("RGB", (512, 512), (5, 5, 5)),
        "random_noise.jpg": Image.fromarray(np.random.default_rng(42).integers(0, 255, (512, 512, 3), dtype=np.uint8)),
        "blurry_green.jpg": Image.new("RGB", (512, 512), (50, 140, 50)).filter(ImageFilter.GaussianBlur(radius=8)),
    }

    failures = []
    for name, image in cases.items():
        path = args.output_dir / name
        image.save(path)
        payload = image_to_bytes(image)
        result = validate_image_bytes(payload, settings)
        print(f"{name}: {result.status} - {result.message}")
        if result.status == "success":
            failures.append(name)

    if failures:
        raise AssertionError("Expected invalid images to be rejected: " + ", ".join(failures))
    print("Invalid image validation tests passed.")


def image_to_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


if __name__ == "__main__":
    main()
