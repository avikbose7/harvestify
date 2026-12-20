from __future__ import annotations

import unittest

import numpy as np

from config import load_settings
from services.disease_service import (
    calibrate_probabilities,
    confidence_status_for_score,
    crop_confidences_from_probabilities,
    is_rank_supported_prediction,
    normalize_crop_name,
    top_predictions_from_probabilities,
)
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, parse_problem_class


class DiseaseServiceHelperTest(unittest.TestCase):
    def test_temperature_scaling_reduces_overconfidence(self) -> None:
        probabilities = np.array([0.97, 0.02, 0.01])
        calibrated = calibrate_probabilities(probabilities, temperature=1.5)
        self.assertLess(calibrated[0], probabilities[0])
        self.assertAlmostEqual(float(np.sum(calibrated)), 1.0, places=6)

    def test_crop_confidence_groups_class_probabilities(self) -> None:
        class_names = [
            "Apple___Apple_scab",
            "Apple___healthy",
            "Grape___Esca_(Black_Measles)",
        ]
        probabilities = np.array([0.35, 0.25, 0.40])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        self.assertEqual(crops[0]["crop_detected"], "Apple")
        self.assertEqual(crops[0]["confidence"], 60.0)

    def test_top_predictions_can_be_filtered_to_detected_crop(self) -> None:
        class_names = [
            "Apple___Apple_scab",
            "Grape___Esca_(Black_Measles)",
            "Apple___Black_rot",
        ]
        probabilities = np.array([0.20, 0.60, 0.15])
        filtered = top_predictions_from_probabilities(
            probabilities,
            class_names,
            top_k=3,
            crop_filter="Apple",
        )
        self.assertEqual(len(filtered), 2)
        self.assertTrue(all(item["crop_detected"] == "Apple" for item in filtered))
        self.assertTrue(all(item["problem_type"] == "Disease" for item in filtered))
        self.assertEqual(filtered[0]["class_name"], "Apple___Apple_scab")

    def test_pest_and_unknown_classes_are_not_forced_into_crop_diseases(self) -> None:
        class_names = [
            "Pest___Mealybug",
            "Unknown___Human",
            "Tomato___Bacterial_spot",
        ]
        probabilities = np.array([0.70, 0.20, 0.10])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        predictions = top_predictions_from_probabilities(probabilities, class_names, top_k=3)
        self.assertEqual(crops[0]["crop_detected"], "Tomato")
        self.assertEqual(predictions[0]["problem_type"], "Pest")
        self.assertEqual(predictions[0]["diagnosis"], "Mealybug")
        self.assertEqual(predictions[1]["problem_type"], "Unknown")

    def test_negative_image_classes_are_supported_unknown_classes(self) -> None:
        negative_classes = [
            "Unknown___Human",
            "Unknown___Animal",
            "Unknown___Vehicle",
            "Unknown___Building",
            "Unknown___Food",
            "Unknown___Random_object",
            "Unknown___Multiple_unclear_objects",
            "Unknown___Unsupported_crop",
            "Unknown___Blurry_image",
            "Unknown___Dark_image",
            "Unknown___Overexposed_image",
            "Unknown___Unclear_image",
        ]
        for class_name in negative_classes:
            with self.subTest(class_name=class_name):
                self.assertIn(class_name, SUPPORTED_PROBLEM_CLASSES)
                class_info = parse_problem_class(class_name)
                self.assertEqual(class_info.problem_type, "Unknown")
                self.assertFalse(class_info.is_crop_specific)

    def test_negative_image_classes_do_not_raise_crop_confidence(self) -> None:
        class_names = [
            "Unknown___Human",
            "Unknown___Animal",
            "Unknown___Vehicle",
            "Unknown___Unsupported_crop",
            "Tomato___Bacterial_spot",
        ]
        probabilities = np.array([0.30, 0.25, 0.20, 0.15, 0.10])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        predictions = top_predictions_from_probabilities(probabilities, class_names, top_k=3)
        self.assertEqual(crops[0]["crop_detected"], "Tomato")
        self.assertEqual(crops[0]["confidence"], 10.0)
        self.assertTrue(all(item["problem_type"] == "Unknown" for item in predictions))

    def test_confidence_status_thresholds(self) -> None:
        settings = load_settings()
        self.assertEqual(confidence_status_for_score(0.90, settings), "high_confidence")
        self.assertEqual(confidence_status_for_score(0.82, settings), "warning_confidence")
        self.assertEqual(confidence_status_for_score(0.75, settings), "top3_only")
        self.assertEqual(confidence_status_for_score(0.65, settings), "top3_only")
        self.assertEqual(confidence_status_for_score(0.50, settings), "uncertain")

    def test_crop_name_normalization(self) -> None:
        self.assertEqual(normalize_crop_name("Corn_(maize)"), "corn")
        self.assertEqual(normalize_crop_name("Pepper, bell"), "pepper bell")

    def test_rank_supported_prediction_promotes_clear_margin(self) -> None:
        predictions = [
            {"problem_type": "Disease", "confidence": 38.5},
            {"problem_type": "Disease", "confidence": 12.89},
            {"problem_type": "Healthy", "confidence": 8.0},
        ]
        self.assertTrue(is_rank_supported_prediction(0.385, predictions, 0.99))

    def test_rank_supported_prediction_rejects_ambiguous_or_unknown(self) -> None:
        ambiguous = [
            {"problem_type": "Disease", "confidence": 38.5},
            {"problem_type": "Disease", "confidence": 31.0},
        ]
        unknown = [{"problem_type": "Unknown", "confidence": 45.0}]
        self.assertFalse(is_rank_supported_prediction(0.385, ambiguous, 0.99))
        self.assertFalse(is_rank_supported_prediction(0.45, unknown, 0.99))
        self.assertFalse(is_rank_supported_prediction(0.385, ambiguous, 0.70))

    def test_rank_supported_prediction_rejects_low_confidence_healthy(self) -> None:
        predictions = [
            {"problem_type": "Healthy", "confidence": 35.61},
            {"problem_type": "Disease", "confidence": 1.65},
            {"problem_type": "Disease", "confidence": 1.16},
        ]
        self.assertFalse(is_rank_supported_prediction(0.3561, predictions, 0.99))


if __name__ == "__main__":
    unittest.main()
