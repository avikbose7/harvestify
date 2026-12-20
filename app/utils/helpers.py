from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path
from typing import Any

from flask import Request


@dataclass
class ServiceResult:
    status: str
    message: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "success"

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"status": self.status}
        if self.message:
            payload["message"] = self.message
        if self.errors:
            payload["errors"] = self.errors
        payload.update(self.data)
        return payload


def wants_json_response(request: Request) -> bool:
    if request.args.get("format") == "json":
        return True
    best_match = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best_match == "application/json" and (
        request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]
    )


def sanitize_text(value: str | None, max_length: int = 80) -> str:
    if value is None:
        return ""
    normalized = re.sub(r"\s+", " ", value).strip()
    return normalized[:max_length]


def parse_int_field(
    form: dict[str, Any],
    field_name: str,
    label: str,
    minimum: int,
    maximum: int,
    errors: list[str],
) -> int | None:
    value = sanitize_text(form.get(field_name))
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a whole number.")
        return None

    if parsed < minimum or parsed > maximum:
        errors.append(f"{label} must be between {minimum} and {maximum}.")
        return None
    return parsed


def parse_float_field(
    form: dict[str, Any],
    field_name: str,
    label: str,
    minimum: float,
    maximum: float,
    errors: list[str],
) -> float | None:
    value = sanitize_text(form.get(field_name))
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a number.")
        return None

    if parsed < minimum or parsed > maximum:
        errors.append(f"{label} must be between {minimum:g} and {maximum:g}.")
        return None
    return parsed


def clean_html_text(value: str) -> str:
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", " ", value)
    value = unescape(value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n\s+", "\n", value)
    return value.strip()


def split_numbered_items(value: str) -> list[str]:
    parts = re.split(r"(?:^|\n)\s*\d+\.\s*", value)
    items: list[str] = []
    for part in parts:
        item = re.sub(r"\s+", " ", part).strip(" .\n\t")
        if item:
            items.append(item)
    return items


def path_exists_label(path: Path) -> str:
    return str(path) if path.exists() else f"{path} (missing)"
