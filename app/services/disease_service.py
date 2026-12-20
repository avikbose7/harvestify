from __future__ import annotations

import json
import logging
import re
from typing import Any

import numpy as np
from PIL import Image
from werkzeug.datastructures import FileStorage

from config import Settings
from utils.disease import disease_dic
from utils.helpers import ServiceResult, clean_html_text, split_numbered_items
from utils.gradcam import generate_gradcam_data_url
from utils.image_validation import (
    INVALID_IMAGE_MESSAGE,
    ImageValidationResult,
    PLANT_LABELS,
    validate_camera_image_data,
    validate_uploaded_image,
)
from utils.problem_taxonomy import (
    display_crop_name as taxonomy_display_crop_name,
    normalize_crop_name as normalize_problem_crop_name,
    parse_problem_class,
)
from services.external_disease_api import CropHealthApiClient


logger = logging.getLogger(__name__)

DISEASE_CLASSES = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___healthy",
    "Blueberry___healthy",
    "Cherry_(including_sour)___Powdery_mildew",
    "Cherry_(including_sour)___healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn_(maize)___Common_rust_",
    "Corn_(maize)___Northern_Leaf_Blight",
    "Corn_(maize)___healthy",
    "Grape___Black_rot",
    "Grape___Esca_(Black_Measles)",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
    "Grape___healthy",
    "Orange___Haunglongbing_(Citrus_greening)",
    "Peach___Bacterial_spot",
    "Peach___healthy",
    "Pepper,_bell___Bacterial_spot",
    "Pepper,_bell___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___healthy",
    "Raspberry___healthy",
    "Soybean___healthy",
    "Squash___Powdery_mildew",
    "Strawberry___Leaf_scorch",
    "Strawberry___healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
]

UNCERTAIN_DISEASE_MESSAGE = (
    "Disease could not be identified with enough confidence. Please upload a "
    "clearer leaf image or consult an agriculture expert."
)
LOW_CONFIDENCE_TOP3_MESSAGE = (
    "Disease could not be predicted confidently. Review the top possible matches "
    "and upload a clearer close-up leaf image."
)
WARNING_CONFIDENCE_MESSAGE = (
    "This prediction is plausible but not highly confident. Please verify with a "
    "clearer image or an agriculture expert before applying treatment."
)
RANK_SUPPORTED_WARNING_MESSAGE = (
    "The model found a likely match, but confidence is moderate. Please verify the "
    "visible symptoms before using this result for treatment decisions."
)
UNKNOWN_CROP_MESSAGE = "Unknown crop. Please upload a clearer image."
LOW_CROP_CONFIDENCE_MESSAGE = (
    "The crop could not be identified confidently. Review the possible matches "
    "or upload another clear close-up image of the affected leaf."
)
CROP_DISEASE_MISMATCH_MESSAGE = (
    "Detected crop and top disease candidate do not match. Please upload a clearer "
    "close-up image of a single supported crop leaf."
)


class DiseaseService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._torch: Any | None = None
        self._tensorflow: Any | None = None
        self._model_backend = ""
        self._model_loaded = False
        self._model_error = ""
        self._class_names: list[str] = []
        self._preprocessing_config: dict[str, Any] = {}
        self._external_api = CropHealthApiClient(settings)

    @property
    def model_status(self) -> dict[str, str | bool]:
        self._load_model()
        model_path = (
            self.settings.disease_keras_model_path
            if self._model_backend == "keras"
            else self.settings.disease_model_path
        )
        return {
            "available": self._model is not None,
            "path": str(model_path),
            "backend": self._model_backend or "none",
            "error": self._model_error,
        }

    def predict_upload(self, file: FileStorage) -> ServiceResult:
        validation = validate_uploaded_image(file, self.settings)
        return self._predict_validated_image(validation)

    def predict_camera_image(self, data_url: str) -> ServiceResult:
        validation = validate_camera_image_data(data_url, self.settings)
        return self._predict_validated_image(validation)

    def _predict_validated_image(self, validation: ImageValidationResult) -> ServiceResult:
        if not validation.ok:
            return ServiceResult(
                validation.status,
                validation.message or INVALID_IMAGE_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "diagnosis": "Invalid image",
                    "image_label": validation.label,
                    "image_confidence": round(validation.confidence * 100, 2),
                    "image_quality": validation.metrics or {},
                },
            )

        if validation.label not in PLANT_LABELS or validation.image is None:
            return ServiceResult(
                "invalid_image",
                INVALID_IMAGE_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "diagnosis": "Invalid image",
                    "image_label": validation.label,
                },
            )

        external_result = self._external_api.predict(validation)
        if external_result is not None:
            return external_result

        model = self._load_model()
        if model is None:
            logger.error("Disease prediction unavailable: %s", self._model_error or "model not loaded")
            return ServiceResult(
                "model_unavailable",
                "Disease prediction is temporarily unavailable. Please try again later.",
                data={"prediction": None},
                errors=[self._model_error] if self._model_error else [],
            )

        probabilities = self._predict_probabilities(validation.image)
        if probabilities is None or probabilities.size == 0:
            logger.error("Disease prediction unavailable: probability output was empty.")
            return ServiceResult(
                "model_unavailable",
                "Disease prediction is temporarily unavailable. Please try again later.",
                data={"prediction": None},
                errors=[self._model_error] if self._model_error else [],
            )

        temperature = float(self._preprocessing_config.get("temperature", self.settings.disease_temperature))
        probabilities = calibrate_probabilities(probabilities, temperature)
        global_top_predictions = top_predictions_from_probabilities(probabilities, self._class_names, 3)
        if not global_top_predictions:
            return ServiceResult(
                "unknown_prediction",
                UNKNOWN_CROP_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "image_label": validation.label,
                    "image_confidence": round(validation.confidence * 100, 2),
                    "image_quality": validation.metrics or {},
                },
            )

        global_top_prediction = global_top_predictions[0]
        global_problem_type = global_top_prediction["problem_type"]
        crop_candidates = crop_confidences_from_probabilities(probabilities, self._class_names)
        crop_prediction = crop_candidates[0] if crop_candidates else None
        detected_crop = global_top_prediction["crop_detected"]
        crop_confidence = global_top_prediction["confidence"]
        top_predictions = global_top_predictions

        if global_problem_type in {"Disease", "Healthy"}:
            if crop_prediction is None:
                return ServiceResult(
                    "unknown_crop",
                    UNKNOWN_CROP_MESSAGE,
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "top_predictions": global_top_predictions,
                        "top3Predictions": global_top_predictions,
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "image_quality": validation.metrics or {},
                    },
                )

            detected_crop = crop_prediction["crop_detected"]
            crop_confidence = crop_prediction["confidence"]
            rank_supported_crop = is_rank_supported_prediction(
                global_top_prediction["confidence"] / 100.0,
                global_top_predictions,
                validation.confidence,
            )
            if crop_confidence / 100.0 < self.settings.disease_crop_confidence_threshold and not rank_supported_crop:
                common_payload = self._common_prediction_payload(
                    validation,
                    global_top_prediction,
                    global_top_predictions,
                    crop_candidates[:3],
                    detected_crop,
                    crop_confidence,
                    "low_confidence",
                )
                common_payload["warning"] = LOW_CROP_CONFIDENCE_MESSAGE
                common_payload["warningMessage"] = LOW_CROP_CONFIDENCE_MESSAGE
                return ServiceResult(
                    "low_confidence_prediction",
                    LOW_CROP_CONFIDENCE_MESSAGE,
                    data=common_payload,
                )

            top_predictions = top_predictions_from_probabilities(
                probabilities,
                self._class_names,
                3,
                crop_filter=detected_crop,
            )
            if not top_predictions:
                return ServiceResult(
                    "unsupported_crop",
                    "Unsupported crop. Please upload an image of a supported crop leaf.",
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "crop_detected": detected_crop,
                        "cropDetected": detected_crop,
                        "crop_confidence": crop_confidence,
                        "cropConfidence": crop_confidence,
                        "crop_candidates": crop_candidates[:3],
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "imageValidationScore": round(validation.confidence * 100, 2),
                    },
                )

            crop_disease_mismatch = normalize_crop_name(global_top_prediction["crop_detected"]) != normalize_crop_name(detected_crop)
            if crop_disease_mismatch:
                common_payload = self._common_prediction_payload(
                    validation,
                    top_predictions[0],
                    top_predictions,
                    crop_candidates[:3],
                    detected_crop,
                    crop_confidence,
                    "low_confidence",
                )
                common_payload["warning"] = CROP_DISEASE_MISMATCH_MESSAGE
                common_payload["warningMessage"] = CROP_DISEASE_MISMATCH_MESSAGE
                common_payload["global_top_prediction"] = global_top_prediction
                return ServiceResult(
                    "low_confidence_prediction",
                    CROP_DISEASE_MISMATCH_MESSAGE,
                    data=common_payload,
                )

        top_prediction = top_predictions[0]
        confidence = top_prediction["confidence"] / 100.0
        confidence_status = confidence_status_for_score(confidence, self.settings)
        if confidence_status == "uncertain" and is_rank_supported_prediction(confidence, top_predictions, validation.confidence):
            confidence_status = "warning_confidence"
        common_payload = self._common_prediction_payload(
            validation,
            top_prediction,
            top_predictions,
            crop_candidates[:3],
            detected_crop,
            crop_confidence,
            confidence_status,
        )

        if confidence < self.settings.disease_uncertain_confidence_threshold and confidence_status != "warning_confidence":
            return ServiceResult(
                "uncertain_prediction",
                UNCERTAIN_DISEASE_MESSAGE,
                data=common_payload,
            )

        if confidence < self.settings.disease_warning_confidence_threshold and confidence_status != "warning_confidence":
            return ServiceResult(
                "low_confidence_prediction",
                LOW_CONFIDENCE_TOP3_MESSAGE,
                data=common_payload,
            )

        if top_prediction["problem_type"] == "Unknown":
            common_payload["prediction"] = top_prediction["class_name"]
            common_payload["finalPrediction"] = top_prediction["class_name"]
            return ServiceResult(
                "unknown_prediction",
                "The image appears to be unsupported, non-leaf, blurry, or unclear. Please upload a clearer supported crop leaf image.",
                data=common_payload,
            )

        include_explanation = confidence >= self.settings.disease_warning_confidence_threshold
        payload = self._build_prediction_payload(
            top_prediction["class_name"],
            confidence,
            validation.label,
            validation.confidence,
            top_predictions,
            confidence_status,
            include_explanation,
            detected_crop,
            crop_confidence,
            validation.metrics or {},
        )
        payload["model_backend"] = self._model_backend
        heatmap = self._gradcam_heatmap(validation.image, top_prediction["class_name"])
        if heatmap:
            payload["gradcam_heatmap"] = heatmap
            payload["gradcamHeatmap"] = heatmap
        if not include_explanation:
            warning_message = RANK_SUPPORTED_WARNING_MESSAGE if confidence_status == "warning_confidence" else WARNING_CONFIDENCE_MESSAGE
            payload["warning"] = warning_message
            payload["warningMessage"] = warning_message
            payload["explanation_suppressed"] = True
        return ServiceResult("success", "Disease prediction completed.", data=payload)

    def _load_model(self) -> Any | None:
        if self._model_loaded:
            return self._model

        self._model_loaded = True
        keras_model = self._load_keras_model()
        if keras_model is not None:
            return keras_model

        return self._load_legacy_torch_model()

    def _load_keras_model(self) -> Any | None:
        model_path = self.settings.disease_keras_model_path
        class_path = self.settings.disease_class_indices_path
        preprocessing_path = self.settings.disease_preprocessing_config_path
        if not (model_path.exists() and class_path.exists() and preprocessing_path.exists()):
            self._model_error = (
                "Keras disease model artifacts are missing. Expected best_model.keras, "
                "class_indices.json, and preprocessing_config.json. Falling back to legacy model if available."
            )
            logger.warning(self._model_error)
            return None

        try:
            import tensorflow as tf
        except Exception as exc:
            self._model_error = f"TensorFlow is not installed or could not be imported. {exc}"
            logger.warning(self._model_error)
            return None

        try:
            with class_path.open("r", encoding="utf-8") as class_file:
                class_indices = json.load(class_file)
            self._class_names = class_names_from_indices(class_indices)
            with preprocessing_path.open("r", encoding="utf-8") as preprocessing_file:
                self._preprocessing_config = json.load(preprocessing_file)
            self._model = tf.keras.models.load_model(model_path)
        except Exception as exc:
            self._model_error = f"Could not load Keras disease model. {exc}"
            logger.exception("Could not load Keras disease model.")
            self._model = None
            return None

        self._tensorflow = tf
        self._model_backend = "keras"
        self._model_error = ""
        return self._model

    def _load_legacy_torch_model(self) -> Any | None:
        if not self.settings.disease_model_path.exists():
            self._model_error = f"Missing disease model: {self.settings.disease_model_path}"
            logger.warning(self._model_error)
            return None

        try:
            import torch
            from utils.model import ResNet9
        except Exception as exc:
            self._model_error = f"Torch is not installed or could not be imported. {exc}"
            logger.warning(self._model_error)
            return None

        try:
            model = ResNet9(3, len(DISEASE_CLASSES))
            try:
                state_dict = torch.load(
                    self.settings.disease_model_path,
                    map_location=torch.device("cpu"),
                    weights_only=True,
                )
            except TypeError:
                state_dict = torch.load(
                    self.settings.disease_model_path,
                    map_location=torch.device("cpu"),
                )
            model.load_state_dict(state_dict)
            model.eval()
        except Exception as exc:
            self._model_error = f"Could not load disease model. {exc}"
            logger.exception("Could not load legacy disease model.")
            return None

        self._torch = torch
        self._model = model
        self._model_backend = "torch_legacy"
        self._class_names = DISEASE_CLASSES
        return self._model

    def _predict_probabilities(self, image: Image.Image) -> np.ndarray | None:
        if self._model_backend == "keras":
            return self._predict_probabilities_keras(image)
        if self._model_backend == "torch_legacy":
            return self._predict_probabilities_torch(image)
        return None

    def _predict_probabilities_keras(self, image: Image.Image) -> np.ndarray | None:
        if self._model is None:
            return None

        array = self._prepare_keras_input(image)
        probabilities = np.asarray(self._model.predict(np.expand_dims(array, 0), verbose=0))[0]
        return normalize_probabilities(probabilities)

    def _prepare_keras_input(self, image: Image.Image) -> np.ndarray:
        image_size = self._preprocessing_config.get("image_size", [300, 300])
        width, height = int(image_size[0]), int(image_size[1])
        resized = image.convert("RGB").resize((width, height))
        array = np.asarray(resized).astype(np.float32)

        if self._preprocessing_config.get("input_pixel_range") == "0_1":
            array = array / 255.0
        elif not self._preprocessing_config.get("preprocessing_inside_model", False):
            array = self._apply_keras_preprocessing(array)

        return array

    def _gradcam_heatmap(self, image: Image.Image, class_name: str) -> str:
        if self._model_backend != "keras" or self._tensorflow is None or self._model is None:
            return ""
        try:
            class_index = self._class_names.index(class_name)
            model_input = self._prepare_keras_input(image)
            return generate_gradcam_data_url(self._tensorflow, self._model, image, model_input, class_index)
        except Exception:
            logger.exception("Grad-CAM generation failed.")
            return ""

    def _apply_keras_preprocessing(self, array: np.ndarray) -> np.ndarray:
        if self._tensorflow is None:
            return array
        preprocessing_name = self._preprocessing_config.get("preprocessing_function")
        if not preprocessing_name:
            return array
        try:
            module = getattr(self._tensorflow.keras.applications, str(preprocessing_name))
            return np.asarray(module.preprocess_input(array.copy()), dtype=np.float32)
        except Exception:
            return array

    def _predict_probabilities_torch(self, image: Image.Image) -> np.ndarray | None:
        if self._model is None or self._torch is None:
            return None

        resized = image.convert("RGB").resize((256, 256))
        array = np.asarray(resized).astype(np.float32) / 255.0
        tensor = self._torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0)

        with self._torch.no_grad():
            logits = self._model(tensor)
            probabilities = self._torch.nn.functional.softmax(logits, dim=1)[0].cpu().numpy()

        return normalize_probabilities(probabilities)

    def _common_prediction_payload(
        self,
        validation: ImageValidationResult,
        top_prediction: dict[str, Any],
        top_predictions: list[dict[str, Any]],
        crop_candidates: list[dict[str, Any]],
        detected_crop: str,
        crop_confidence: float,
        confidence_status: str,
    ) -> dict[str, Any]:
        return {
            "prediction": None,
            "finalPrediction": None,
            "top_prediction": top_prediction,
            "top_predictions": top_predictions,
            "top3Predictions": top_predictions,
            "crop_detected": detected_crop,
            "cropDetected": detected_crop,
            "crop_confidence": crop_confidence,
            "cropConfidence": crop_confidence,
            "problem_type": top_prediction["problem_type"],
            "problemType": top_prediction["problem_type"],
            "diagnosis": top_prediction["diagnosis"],
            "disease_name": top_prediction["diagnosis"],
            "confidence": top_prediction["confidence"],
            "diseaseConfidence": top_prediction["confidence"],
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "image_label": validation.label,
            "image_confidence": round(validation.confidence * 100, 2),
            "imageValidationScore": round(validation.confidence * 100, 2),
            "image_quality": validation.metrics or {},
            "model_backend": self._model_backend,
            "crop_candidates": crop_candidates,
        }

    def _build_prediction_payload(
        self,
        disease_class: str,
        confidence: float,
        image_label: str,
        image_confidence: float,
        top_predictions: list[dict[str, Any]],
        confidence_status: str,
        include_explanation: bool,
        detected_crop: str,
        crop_confidence: float,
        image_quality: dict[str, float],
    ) -> dict[str, Any]:
        class_info = parse_problem_class(disease_class)
        reason, recommendations = problem_details(disease_class) if include_explanation else ("", [])
        guidance = structured_problem_guidance(class_info.problem_type, class_info.diagnosis, reason, recommendations)

        return {
            "prediction": disease_class,
            "finalPrediction": disease_class,
            "crop_detected": detected_crop,
            "cropDetected": detected_crop,
            "crop_confidence": crop_confidence,
            "cropConfidence": crop_confidence,
            "problem_type": class_info.problem_type,
            "problemType": class_info.problem_type,
            "diagnosis": class_info.diagnosis,
            "disease_name": class_info.diagnosis,
            "confidence": round(confidence * 100, 2),
            "diseaseConfidence": round(confidence * 100, 2),
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "top_prediction": top_predictions[0],
            "top_predictions": top_predictions,
            "top3Predictions": top_predictions,
            "image_label": image_label,
            "image_confidence": round(image_confidence * 100, 2),
            "imageValidationScore": round(image_confidence * 100, 2),
            "image_quality": image_quality,
            "severity": severity_for_confidence(confidence, class_info.problem_type),
            "symptoms_visible": guidance["symptoms_visible"],
            "symptoms": guidance["symptoms_visible"],
            "causes": guidance["causes"],
            "reason": reason,
            "organic_treatment": guidance["organic_treatment"],
            "chemical_treatment": guidance["chemical_treatment"],
            "prevention_tips": guidance["prevention_tips"],
            "recommended_fertilizers": guidance["recommended_fertilizers"],
            "recommended_pesticides": guidance["recommended_pesticides"],
            "treatment": recommendations or guidance["organic_treatment"] + guidance["chemical_treatment"],
            "prevention": guidance["prevention_tips"],
        }


def class_names_from_indices(class_indices: dict[str, int]) -> list[str]:
    index_to_name = {int(index): name for name, index in class_indices.items()}
    return [index_to_name[index] for index in sorted(index_to_name)]


def normalize_probabilities(probabilities: np.ndarray) -> np.ndarray:
    values = np.asarray(probabilities, dtype=np.float64)
    values = np.clip(values, 0.0, None)
    total = float(np.sum(values))
    if total <= 0:
        return np.full_like(values, 1.0 / max(1, values.size), dtype=np.float64)
    return values / total


def calibrate_probabilities(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    """Apply temperature scaling to reduce overconfident softmax outputs.

    A temperature above 1.0 softens the distribution. This does not replace
    validation-set calibration, but it gives a configurable production safety
    valve until a trained calibration temperature is exported with the model.
    """

    values = normalize_probabilities(probabilities)
    safe_temperature = max(0.05, float(temperature))
    if abs(safe_temperature - 1.0) < 1e-6:
        return values
    logits = np.log(np.clip(values, 1e-8, 1.0))
    scaled = logits / safe_temperature
    scaled -= np.max(scaled)
    exp_values = np.exp(scaled)
    return exp_values / float(np.sum(exp_values))


def crop_confidences_from_probabilities(
    probabilities: np.ndarray,
    class_names: list[str],
) -> list[dict[str, Any]]:
    crop_scores: dict[str, float] = {}
    crop_display: dict[str, str] = {}
    for class_name, probability in zip(class_names, probabilities):
        class_info = parse_problem_class(class_name)
        if not class_info.is_crop_specific:
            continue
        crop_key = normalize_crop_name(class_info.crop_detected)
        crop_scores[crop_key] = crop_scores.get(crop_key, 0.0) + float(probability)
        crop_display[crop_key] = class_info.crop_detected

    return [
        {
            "crop_detected": crop_display[crop_key],
            "cropDetected": crop_display[crop_key],
            "confidence": round(score * 100, 2),
        }
        for crop_key, score in sorted(crop_scores.items(), key=lambda item: item[1], reverse=True)
    ]


def top_predictions_from_probabilities(
    probabilities: np.ndarray,
    class_names: list[str],
    top_k: int,
    crop_filter: str | None = None,
) -> list[dict[str, Any]]:
    crop_filter_key = normalize_crop_name(crop_filter) if crop_filter else None
    candidate_indices = []
    for index, class_name in enumerate(class_names):
        class_info = parse_problem_class(class_name)
        if crop_filter_key is None or normalize_crop_name(class_info.crop_detected) == crop_filter_key:
            candidate_indices.append(index)

    ranked_indices = sorted(candidate_indices, key=lambda index: float(probabilities[index]), reverse=True)
    top_indices = ranked_indices[:top_k]
    predictions: list[dict[str, Any]] = []
    for index in top_indices:
        class_name = class_names[int(index)]
        class_info = parse_problem_class(class_name)
        predictions.append(
            {
                "class_name": class_name,
                "crop_detected": class_info.crop_detected,
                "cropDetected": class_info.crop_detected,
                "problem_type": class_info.problem_type,
                "problemType": class_info.problem_type,
                "diagnosis": class_info.diagnosis,
                "disease_name": class_info.diagnosis,
                "diseaseName": class_info.diagnosis,
                "confidence": round(float(probabilities[int(index)]) * 100, 2),
            }
        )
    return predictions


def confidence_status_for_score(confidence: float, settings: Settings) -> str:
    if confidence >= settings.disease_confidence_threshold:
        return "high_confidence"
    if confidence >= settings.disease_warning_confidence_threshold:
        return "warning_confidence"
    if confidence >= settings.disease_top3_confidence_threshold:
        return "top3_only"
    return "uncertain"


def is_rank_supported_prediction(confidence: float, top_predictions: list[dict[str, Any]], image_confidence: float) -> bool:
    """Allow a cautious diagnosis when a label-smoothed model is under-confident.

    Label smoothing, MixUp, and CutMix improve generalization but can reduce raw
    softmax scores. This only promotes a result when the image is clearly valid
    and the top prediction is meaningfully ahead of the next class.
    """

    if image_confidence < 0.90 or not top_predictions:
        return False
    top = top_predictions[0]
    if top.get("problem_type") == "Unknown":
        return False
    if top.get("problem_type") == "Healthy" and confidence < 0.70:
        return False
    if confidence < 0.35:
        return False
    second_confidence = float(top_predictions[1]["confidence"]) / 100.0 if len(top_predictions) > 1 else 0.0
    return (confidence - second_confidence) >= 0.15


def crop_and_disease_name(disease_class: str) -> tuple[str, str]:
    class_info = parse_problem_class(disease_class)
    return class_info.crop_detected, class_info.diagnosis


def normalize_crop_name(crop_name: str | None) -> str:
    return normalize_problem_crop_name(crop_name)


def display_crop_name(crop_name: str) -> str:
    return taxonomy_display_crop_name(crop_name)


def problem_details(problem_class: str) -> tuple[str, list[str]]:
    class_info = parse_problem_class(problem_class)
    if class_info.problem_type == "Pest":
        return pest_details(class_info.diagnosis)
    if class_info.problem_type == "Healthy":
        return (
            "The leaf appears healthy based on the model output.",
            [
                "Continue regular scouting for pests and disease symptoms.",
                "Maintain balanced irrigation and crop nutrition.",
                "Recheck if new spots, curling, webbing, or insects appear.",
            ],
        )
    if class_info.problem_type == "Unknown":
        return (
            "The model classified this image as unsupported, non-leaf, blurry, or unclear.",
            [
                "Upload a close-up image of one supported crop leaf.",
                "Use natural daylight and keep the leaf in focus.",
                "Consult an agriculture expert if the issue is urgent.",
            ],
        )

    return disease_details(problem_class)


def severity_for_confidence(confidence: float, problem_type: str) -> str:
    if problem_type == "Healthy":
        return "None"
    if confidence >= 0.92:
        return "High"
    if confidence >= 0.84:
        return "Medium"
    return "Low"


def structured_problem_guidance(
    problem_type: str,
    diagnosis: str,
    reason: str,
    recommendations: list[str],
) -> dict[str, list[str]]:
    if problem_type == "Healthy":
        return {
            "symptoms_visible": ["No major disease symptoms were identified with high confidence."],
            "causes": ["The leaf pattern is closest to a healthy class."],
            "organic_treatment": ["No treatment is required. Continue routine crop scouting."],
            "chemical_treatment": ["No chemical treatment is recommended for a healthy prediction."],
            "prevention_tips": [
                "Maintain balanced irrigation and nutrition.",
                "Inspect leaves regularly for early pest or disease symptoms.",
            ],
            "recommended_fertilizers": ["Use crop-stage maintenance fertilizer only if soil testing indicates a need."],
            "recommended_pesticides": ["No pesticide is recommended unless pests are observed."],
        }

    if problem_type == "Pest":
        return {
            "symptoms_visible": [
                f"Visible pest pattern consistent with {diagnosis}.",
                "Look for insects, eggs, webbing, sticky honeydew, or leaf stippling.",
            ],
            "causes": [reason or "Pest pressure can increase with dense canopy, stressed plants, and poor scouting intervals."],
            "organic_treatment": [
                "Remove heavily infested leaves where practical.",
                "Use neem oil or insecticidal soap according to label directions.",
                "Encourage beneficial insects when possible.",
            ],
            "chemical_treatment": [
                "Use a locally registered pesticide only after confirming the pest.",
                "Rotate active ingredients to reduce resistance risk.",
            ],
            "prevention_tips": [
                "Inspect the underside of leaves weekly.",
                "Avoid excessive nitrogen that promotes soft pest-prone growth.",
                "Remove weeds and alternate hosts near the crop.",
            ],
            "recommended_fertilizers": ["Apply balanced fertilizer based on soil test results; avoid excess nitrogen."],
            "recommended_pesticides": ["Neem-based spray", "Insecticidal soap", "Locally recommended selective pesticide after expert confirmation"],
        }

    if problem_type == "Unknown":
        return {
            "symptoms_visible": ["The image is unclear, unsupported, or does not show a supported crop leaf clearly."],
            "causes": ["Low image quality, unsupported crop, non-leaf image, or symptoms outside the trained classes."],
            "organic_treatment": ["Upload a clearer close-up leaf image before applying any treatment."],
            "chemical_treatment": ["Do not apply chemical treatment based on an uncertain prediction."],
            "prevention_tips": ["Use natural daylight, keep the leaf in focus, and photograph one leaf at a time."],
            "recommended_fertilizers": ["Use soil-test-based fertilizer guidance."],
            "recommended_pesticides": ["No pesticide recommendation is available for an unknown result."],
        }

    return {
        "symptoms_visible": [
            f"Leaf symptoms are consistent with {diagnosis}.",
            "Compare the highlighted leaf areas with visible spots, lesions, discoloration, or blight patterns.",
        ],
        "causes": [reason or "Disease pressure can be influenced by weather, susceptible varieties, crop residue, and plant stress."],
        "organic_treatment": [
            "Remove and destroy severely infected leaves where practical.",
            "Improve airflow around the crop canopy.",
            "Use approved biological or copper-based products only where suitable for the crop and disease.",
        ],
        "chemical_treatment": recommendations[:3] if recommendations else [
            "Use a locally registered fungicide or bactericide only after confirming the disease.",
            "Follow label rate, pre-harvest interval, and safety directions.",
        ],
        "prevention_tips": [
            "Use resistant varieties when available.",
            "Avoid overhead irrigation late in the day.",
            "Rotate crops and remove infected residue after harvest.",
            "Scout fields regularly and act early.",
        ],
        "recommended_fertilizers": [
            "Maintain balanced NPK based on soil testing.",
            "Avoid excessive nitrogen, which can worsen some foliar disease pressure.",
        ],
        "recommended_pesticides": [
            "Use only locally registered products for the confirmed crop and disease.",
            "Rotate fungicide groups to reduce resistance risk.",
        ],
    }


def pest_details(diagnosis: str) -> tuple[str, list[str]]:
    pest_name = diagnosis.lower()
    common_steps = [
        "Isolate heavily infested leaves where practical and inspect nearby plants.",
        "Use a strong water spray or gentle wiping to remove visible insects.",
        "Apply insecticidal soap or neem-based spray according to label directions.",
        "Repeat scouting after 5 to 7 days because eggs and hidden insects may remain.",
    ]
    if "mealybug" in pest_name:
        return (
            "White cotton-like insect clusters or sticky honeydew can indicate mealybug infestation.",
            [
                "Remove visible mealybugs with a cotton swab dipped in diluted alcohol where safe for the crop.",
                *common_steps,
                "Control ants because they can protect mealybugs for honeydew.",
            ],
        )
    if "aphid" in pest_name:
        return (
            "Small soft-bodied insects on tender shoots can cause curling, yellowing, and sticky honeydew.",
            [
                *common_steps,
                "Encourage natural enemies such as lady beetles and lacewings when possible.",
                "Avoid excessive nitrogen, which can encourage soft growth attractive to aphids.",
            ],
        )
    if "whitefly" in pest_name:
        return (
            "Tiny white flying insects on leaf undersides can transmit viruses and cause yellowing.",
            [
                "Use yellow sticky traps for monitoring adult whiteflies.",
                *common_steps,
                "Remove heavily infested lower leaves only when it will not stress the crop.",
            ],
        )
    if "scale" in pest_name:
        return (
            "Scale insects appear as small fixed bumps on stems or leaves and can produce honeydew.",
            [
                "Prune heavily infested twigs where suitable.",
                "Use horticultural oil or insecticidal soap according to label directions.",
                "Repeat treatment because armored scales can be difficult to control.",
                "Monitor ants and honeydew buildup.",
            ],
        )
    if "spider" in pest_name:
        return (
            "Fine webbing, stippling, and bronzing can indicate spider mite pressure.",
            [
                "Increase humidity around plants where crop conditions allow.",
                "Spray leaf undersides with water to reduce mite numbers.",
                "Use a registered miticide or insecticidal soap when infestation is severe.",
                "Avoid broad-spectrum insecticides that can remove mite predators.",
            ],
        )
    return (
        "The model detected a likely insect pest instead of a crop disease.",
        common_steps,
    )


def disease_details(disease_class: str) -> tuple[str, list[str]]:
    html = disease_dic.get(disease_class, "")
    text = clean_html_text(html)

    cause = ""
    cause_match = re.search(
        r"Cause of disease:\s*(.*?)(?:How to prevent/cure the disease|$)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if cause_match:
        cause = re.sub(r"\s+", " ", cause_match.group(1)).strip()
    elif text:
        cause = re.sub(r"\s+", " ", text).strip()

    recommendations: list[str] = []
    recommendation_match = re.search(
        r"How to prevent/cure the disease\s*(.*)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if recommendation_match:
        recommendations = split_numbered_items(recommendation_match.group(1))

    return cause, recommendations
