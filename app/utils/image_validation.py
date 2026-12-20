from __future__ import annotations

import base64
import binascii
import io
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

from config import Settings


Image.MAX_IMAGE_PIXELS = 20_000_000

PLANT_LABELS = {"plant_leaf", "plant_full", "crop_field"}
INVALID_IMAGE_MESSAGE = (
    "Please upload a clear plant or leaf image. The uploaded image does not "
    "appear to be a valid crop/plant image."
)
LOW_CONFIDENCE_IMAGE_MESSAGE = (
    "Unable to confirm this is a clear plant/leaf image. Please upload a better image."
)
BLURRY_IMAGE_MESSAGE = "Image is too blurry. Please upload a clear image."
DATA_URL_PATTERN = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$", re.IGNORECASE | re.DOTALL)
MIME_TO_EXTENSION = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


@dataclass
class ImageValidationResult:
    status: str
    message: str
    label: str = "unclear"
    confidence: float = 0.0
    image: Image.Image | None = None
    metrics: dict[str, float] | None = None

    @property
    def ok(self) -> bool:
        return self.status == "success" and self.label in PLANT_LABELS


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    extension = Path(filename).suffix.lower().lstrip(".")
    return bool(extension and extension in allowed_extensions)


def read_upload(file: FileStorage, settings: Settings) -> bytes | None:
    data = file.read(settings.max_upload_bytes + 1)
    if not data or len(data) > settings.max_upload_bytes:
        return None
    return data


def read_camera_data_url(data_url: str, settings: Settings) -> bytes | None:
    match = DATA_URL_PATTERN.match(data_url.strip())
    if not match:
        return None

    mime_type = match.group(1).lower()
    extension = MIME_TO_EXTENSION.get(mime_type)
    if extension not in settings.allowed_image_extensions:
        return None

    try:
        data = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        return None

    if not data or len(data) > settings.max_upload_bytes:
        return None
    return data


def decode_uploaded_image(data: bytes) -> Image.Image | None:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            return image.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError):
        return None


def laplacian_variance(gray: np.ndarray) -> float:
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0

    gray = gray.astype(np.float32)
    center = gray[1:-1, 1:-1]
    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - (4 * center)
    )
    return float(np.var(laplacian))


def connected_component_stats(mask: np.ndarray) -> tuple[int, float]:
    height, width = mask.shape
    visited = np.zeros(mask.shape, dtype=bool)
    component_count = 0
    largest_component = 0

    for start_y, start_x in zip(*np.where(mask)):
        if visited[start_y, start_x]:
            continue

        component_count += 1
        component_size = 0
        stack = [(int(start_y), int(start_x))]
        visited[start_y, start_x] = True

        while stack:
            y, x = stack.pop()
            component_size += 1
            for next_y, next_x in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if (
                    0 <= next_y < height
                    and 0 <= next_x < width
                    and mask[next_y, next_x]
                    and not visited[next_y, next_x]
                ):
                    visited[next_y, next_x] = True
                    stack.append((next_y, next_x))

        largest_component = max(largest_component, component_size)

    return component_count, float(largest_component) / float(height * width)


def classify_image_for_plant(image: Image.Image, settings: Settings) -> ImageValidationResult:
    width, height = image.size
    if width < settings.min_image_width or height < settings.min_image_height:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear")

    analysis_image = image.copy()
    analysis_image.thumbnail((320, 320))
    arr = np.asarray(analysis_image).astype(np.float32)
    gray = np.asarray(analysis_image.convert("L")).astype(np.float32)

    brightness = float(np.mean(gray))
    dark_pixel_ratio = float(np.mean(gray < 35))
    bright_pixel_ratio = float(np.mean(gray > 245))
    if brightness < settings.min_brightness or dark_pixel_ratio > settings.max_dark_pixel_ratio:
        return ImageValidationResult(
            "invalid_image",
            INVALID_IMAGE_MESSAGE,
            "unclear",
            metrics={"brightness": brightness, "dark_pixel_ratio": dark_pixel_ratio},
        )
    if brightness > settings.max_brightness or bright_pixel_ratio > settings.max_bright_pixel_ratio:
        return ImageValidationResult(
            "invalid_image",
            "Image is too bright or overexposed. Please upload a clearer leaf image.",
            "unclear",
            metrics={"brightness": brightness, "bright_pixel_ratio": bright_pixel_ratio},
        )

    blur_score = laplacian_variance(gray)
    if blur_score < settings.min_blur_score:
        return ImageValidationResult(
            "invalid_image",
            BLURRY_IMAGE_MESSAGE,
            "unclear",
            metrics={"blur_score": blur_score},
        )

    red = arr[:, :, 0]
    green = arr[:, :, 1]
    blue = arr[:, :, 2]
    max_channel = np.maximum(np.maximum(red, green), blue)
    min_channel = np.minimum(np.minimum(red, green), blue)
    saturation = np.where(max_channel > 0, (max_channel - min_channel) / max_channel, 0)

    green_leaf_mask = (
        (green > 45)
        & (green > red * 1.05)
        & (green > blue * 1.05)
        & (saturation > 0.16)
    )
    yellow_leaf_mask = (
        (red > 55)
        & (green > 50)
        & (blue < 150)
        & (green > blue * 1.04)
        & (red > blue * 1.06)
        & (saturation > 0.16)
    )
    brown_leaf_mask = (
        (red > 45)
        & (green > 30)
        & (blue < 115)
        & (red > blue * 1.15)
        & (green > blue * 1.02)
        & (saturation > 0.18)
    )
    skin_tone_mask = (
        (red > 95)
        & (green > 40)
        & (blue > 20)
        & (red > green)
        & (red > blue)
        & (np.abs(red - green) > 15)
        & (saturation > 0.18)
    )
    plant_mask = (green_leaf_mask | yellow_leaf_mask | brown_leaf_mask) & (max_channel > 40)

    vegetation_ratio = float(np.mean(plant_mask))
    green_ratio = float(np.mean(green_leaf_mask))
    skin_ratio = float(np.mean(skin_tone_mask))
    saturated_ratio = float(np.mean(saturation > 0.18))
    vertical_edges = np.abs(np.diff(gray, axis=0)) > 18
    horizontal_edges = np.abs(np.diff(gray, axis=1)) > 18
    texture_ratio = float((np.mean(vertical_edges) + np.mean(horizontal_edges)) / 2.0)

    small_mask = np.asarray(
        Image.fromarray(plant_mask.astype(np.uint8) * 255).resize((96, 96))
    ) > 0
    component_count, largest_component_ratio = connected_component_stats(small_mask)

    metrics = {
        "brightness": brightness,
        "blur_score": blur_score,
        "vegetation_ratio": vegetation_ratio,
        "green_ratio": green_ratio,
        "skin_ratio": skin_ratio,
        "largest_component_ratio": largest_component_ratio,
        "component_count": float(component_count),
    }

    if blur_score > 6000 and skin_ratio > 0.18 and green_ratio > 0.18:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear", metrics=metrics)

    if vegetation_ratio < 0.03 and green_ratio < 0.015:
        label = "human" if skin_ratio > 0.18 else "non_plant"
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, label, metrics=metrics)

    if skin_ratio > 0.28 and vegetation_ratio < 0.10:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "human", metrics=metrics)

    if component_count > 45 and largest_component_ratio < 0.05 and vegetation_ratio < 0.20:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear", metrics=metrics)

    vegetation_score = min(1.0, vegetation_ratio / 0.22)
    component_score = min(1.0, largest_component_ratio / 0.14)
    green_score = min(1.0, green_ratio / 0.12)
    texture_score = min(1.0, texture_ratio / 0.08)
    saturation_score = min(1.0, saturated_ratio / 0.35)
    plant_confidence = (
        (0.38 * vegetation_score)
        + (0.26 * component_score)
        + (0.16 * green_score)
        + (0.12 * texture_score)
        + (0.08 * saturation_score)
    )

    if vegetation_ratio >= 0.30 and green_ratio >= 0.08:
        plant_confidence += 0.06
    plant_confidence = min(0.99, plant_confidence)

    if (
        vegetation_ratio < settings.min_visible_plant_ratio
        or plant_confidence < settings.plant_confidence_threshold
    ):
        return ImageValidationResult(
            "low_confidence_image",
            LOW_CONFIDENCE_IMAGE_MESSAGE,
            "unclear",
            round(plant_confidence, 4),
            metrics=metrics,
        )

    if largest_component_ratio >= 0.14:
        label = "plant_leaf"
    elif vegetation_ratio >= 0.28:
        label = "crop_field"
    else:
        label = "plant_full"

    return ImageValidationResult(
        "success",
        "Image passed plant/leaf validation.",
        label,
        round(plant_confidence, 4),
        image=image,
        metrics=metrics,
    )


def validate_uploaded_image(file: FileStorage, settings: Settings) -> ImageValidationResult:
    if not file or not file.filename:
        return ImageValidationResult("invalid_image", "Please choose an image file.", "unclear")

    if not allowed_file(file.filename, settings.allowed_image_extensions):
        return ImageValidationResult(
            "invalid_image",
            "Only JPG, JPEG, PNG, and WEBP images are allowed.",
            "object",
        )

    data = read_upload(file, settings)
    if data is None:
        max_mb = settings.max_upload_bytes / (1024 * 1024)
        return ImageValidationResult(
            "invalid_image",
            f"Image must be smaller than {max_mb:.0f} MB.",
            "unclear",
        )

    return validate_image_bytes(data, settings)


def validate_camera_image_data(data_url: str, settings: Settings) -> ImageValidationResult:
    data = read_camera_data_url(data_url, settings)
    if data is None:
        max_mb = settings.max_upload_bytes / (1024 * 1024)
        return ImageValidationResult(
            "invalid_image",
            f"Captured image must be JPG, PNG, or WEBP and smaller than {max_mb:.0f} MB.",
            "unclear",
        )

    return validate_image_bytes(data, settings)


def validate_image_bytes(data: bytes, settings: Settings) -> ImageValidationResult:
    image = decode_uploaded_image(data)
    if image is None:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear")

    return classify_image_for_plant(image, settings)
