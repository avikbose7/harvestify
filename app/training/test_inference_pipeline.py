from __future__ import annotations

import argparse
import json
import sys
from io import BytesIO
from pathlib import Path

from werkzeug.datastructures import FileStorage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from services.disease_service import DiseaseService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Flask disease inference pipeline against images.")
    parser.add_argument("--images", required=True, type=Path, help="Image file or folder of images.")
    parser.add_argument("--expect-status", choices=["success", "low_confidence_prediction", "uncertain_prediction", "invalid_image"])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = create_app()
    service: DiseaseService = app.extensions["harvestify_services"]["disease"]
    image_paths = [args.images] if args.images.is_file() else sorted(args.images.glob("*"))

    for image_path in image_paths:
        if not image_path.is_file():
            continue
        with image_path.open("rb") as image_file:
            storage = FileStorage(
                stream=BytesIO(image_file.read()),
                filename=image_path.name,
                content_type="image/jpeg",
            )
        result = service.predict_upload(storage)
        payload = result.to_dict()
        print(json.dumps({"image": str(image_path), **payload}, indent=2))
        if args.expect_status and result.status != args.expect_status:
            raise AssertionError(f"{image_path} returned {result.status}, expected {args.expect_status}")


if __name__ == "__main__":
    main()
