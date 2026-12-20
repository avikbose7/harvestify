from __future__ import annotations

from typing import Any

from flask import Flask, current_app, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from config import Settings, load_settings
from services.crop_service import CropInput, CropService
from services.disease_service import DiseaseService
from services.fertilizer_service import FertilizerInput, FertilizerService
from utils.helpers import ServiceResult, wants_json_response


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.secret_key,
        MAX_CONTENT_LENGTH=settings.max_upload_bytes,
        SETTINGS=settings,
    )

    crop_service = CropService(settings)
    fertilizer_service = FertilizerService(settings)
    disease_service = DiseaseService(settings)
    app.extensions["harvestify_services"] = {
        "crop": crop_service,
        "fertilizer": fertilizer_service,
        "disease": disease_service,
    }

    @app.context_processor
    def inject_runtime_flags() -> dict[str, bool]:
        return {"debug_mode": settings.debug_mode}

    @app.get("/")
    def home() -> str:
        return render_template(
            "index.html",
            title="Harvestify - Dashboard",
            model_status=model_status(app) if settings.debug_mode else {},
        )

    @app.get("/crop-recommend")
    def crop_recommend() -> str:
        service: CropService = get_service(app, "crop")
        return render_template(
            "crop.html",
            title="Harvestify - Crop Recommendation",
            weather_enabled=bool(settings.weather_api_key),
            locations=service.india_locations,
            states=service.available_states,
        )

    @app.post("/crop-predict")
    def crop_prediction() -> Any:
        service: CropService = get_service(app, "crop")
        parsed = service.parse_form(request.form)
        if isinstance(parsed, ServiceResult):
            return render_result("crop-result.html", parsed, "Harvestify - Crop Recommendation")

        result = service.predict(parsed)
        return render_result("crop-result.html", result, "Harvestify - Crop Recommendation")

    @app.get("/fertilizer")
    def fertilizer_recommendation() -> str:
        service: FertilizerService = get_service(app, "fertilizer")
        return render_template(
            "fertilizer.html",
            title="Harvestify - Fertilizer Suggestion",
            crops=service.available_crops,
            fertilizer_tolerance=settings.fertilizer_tolerance_units,
        )

    @app.post("/fertilizer-predict")
    def fert_recommend() -> Any:
        service: FertilizerService = get_service(app, "fertilizer")
        parsed = service.parse_form(request.form)
        if isinstance(parsed, ServiceResult):
            return render_result("fertilizer-result.html", parsed, "Harvestify - Fertilizer Suggestion")

        result = service.recommend(parsed)
        return render_result("fertilizer-result.html", result, "Harvestify - Fertilizer Suggestion")

    @app.route("/disease-predict", methods=["GET", "POST"])
    def disease_prediction() -> Any:
        if request.method == "GET":
            return render_template(
                "disease.html",
                title="Harvestify - Disease Detection",
                max_upload_mb=settings.max_upload_bytes // (1024 * 1024),
            )

        service: DiseaseService = get_service(app, "disease")
        uploaded_file = request.files.get("file")
        captured_image_data = request.form.get("captured_image_data", "").strip()

        if uploaded_file is not None and uploaded_file.filename:
            result = service.predict_upload(uploaded_file)
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

        if captured_image_data:
            result = service.predict_camera_image(captured_image_data)
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

        if uploaded_file is None or not uploaded_file.filename:
            result = ServiceResult("invalid_image", "Please upload only a clear plant or leaf image.")
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

    @app.get("/health")
    def health() -> Any:
        return jsonify(
            {
                "status": "ok",
                "models": model_status(app),
                "max_upload_bytes": settings.max_upload_bytes,
            }
        )

    @app.errorhandler(404)
    def not_found(error: Exception) -> tuple[str, int]:
        return (
            render_template(
                "error.html",
                title="Page not found",
                status_code=404,
                heading="Page not found",
                message="The page you are looking for does not exist.",
            ),
            404,
        )

    @app.errorhandler(RequestEntityTooLarge)
    def upload_too_large(error: RequestEntityTooLarge) -> Any:
        result = ServiceResult(
            "invalid_image",
            f"Image must be smaller than {settings.max_upload_bytes // (1024 * 1024)} MB.",
            data={"prediction": None},
        )
        return render_result("disease-result.html", result, "Harvestify - Disease Detection", status_code=413)

    @app.errorhandler(500)
    def server_error(error: Exception) -> tuple[str, int]:
        return (
            render_template(
                "error.html",
                title="Server error",
                status_code=500,
                heading="Something went wrong",
                message="The request could not be completed. Please try again.",
            ),
            500,
        )

    return app


def get_service(app: Flask, name: str) -> CropService | FertilizerService | DiseaseService:
    return app.extensions["harvestify_services"][name]


def model_status(app: Flask) -> dict[str, dict[str, str | bool]]:
    services = app.extensions["harvestify_services"]
    return {
        "crop": services["crop"].model_status,
        "fertilizer": services["fertilizer"].data_status,
        "disease": services["disease"].model_status,
    }


def render_result(
    template_name: str,
    result: ServiceResult,
    title: str,
    status_code: int = 200,
) -> Any:
    payload = result.to_dict()
    current_settings: Settings = current_app.config["SETTINGS"]
    if not current_settings.debug_mode:
        payload = production_safe_payload(payload)
    if wants_json_response(request):
        return jsonify(payload), status_code
    return render_template(template_name, title=title, result=payload), status_code


def production_safe_payload(payload: dict[str, Any]) -> dict[str, Any]:
    safe_payload = dict(payload)
    status = str(safe_payload.get("status", ""))
    for key in [
        "weather_status_message",
        "weather_fallback_reason",
        "weather_source",
        "weather_query",
        "model_backend",
        "global_top_prediction",
    ]:
        safe_payload.pop(key, None)

    if status in {"model_unavailable", "prediction_error"}:
        original_message = str(safe_payload.get("message", "")).lower()
        if "crop" in original_message:
            safe_payload["message"] = "Crop recommendation is temporarily unavailable. Please try again later."
        elif "fertilizer" in original_message:
            safe_payload["message"] = "Fertilizer guidance is temporarily unavailable. Please try again later."
        else:
            safe_payload["message"] = "Disease prediction is temporarily unavailable. Please try again later."
        safe_payload.pop("errors", None)
    elif status == "data_unavailable":
        safe_payload["message"] = "This service is temporarily unavailable. Please try again later."
        safe_payload.pop("errors", None)
    elif status != "validation_error":
        safe_payload.pop("errors", None)

    if "errors" in safe_payload:
        safe_payload["errors"] = [
            error
            for error in safe_payload["errors"]
            if not contains_internal_detail(str(error))
        ]
        if not safe_payload["errors"]:
            safe_payload.pop("errors", None)

    return safe_payload


def contains_internal_detail(value: str) -> bool:
    lowered = value.lower()
    internal_markers = [
        "api key",
        "openweather",
        ".env",
        "fallback",
        "legacy",
        "keras",
        "tensorflow",
        "torch",
        "pickle",
        "model file",
        "model:",
        "c:\\",
        "/models/",
        "traceback",
    ]
    return any(marker in lowered for marker in internal_markers)


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["SETTINGS"].debug)
