from __future__ import annotations

import unittest

from config import load_settings
from services.fertilizer_service import (
    REQUIRED_CROPS,
    FertilizerInput,
    FertilizerService,
    get_nutrient_status,
    get_severity,
)
from utils.helpers import ServiceResult


class FertilizerServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.service = FertilizerService(load_settings())
        self.targets = self.service._load_targets()
        self.tolerance = self.service.settings.fertilizer_tolerance_units

    def _recommend(self, crop: str, n: int, p: int, k: int):
        result = self.service.recommend(
            FertilizerInput(crop, nitrogen=n, phosphorous=p, potassium=k)
        )
        self.assertEqual(result.status, "success")
        return result

    def _analysis_map(self, result) -> dict[str, dict]:
        return {
            nutrient["key"]: nutrient
            for nutrient in result.data["analysis"]
        }

    def _section_map(self, result) -> dict[str, dict]:
        return {
            section["nutrient"]: section
            for section in result.data["recommendation_sections"]
        }

    def test_all_required_crops_have_targets(self) -> None:
        self.assertEqual(set(self.targets), REQUIRED_CROPS)

    def test_helper_uses_tolerance_band(self) -> None:
        status = get_nutrient_status(current_value=90, target_value=80, tolerance=10)
        self.assertEqual(status["status"], "BALANCED")
        self.assertEqual(status["lower_limit"], 70)
        self.assertEqual(status["upper_limit"], 90)

    def test_severity_thresholds(self) -> None:
        self.assertEqual(get_severity("BALANCED", 2), "None")
        self.assertEqual(get_severity("LOW", 10), "Mild")
        self.assertEqual(get_severity("LOW", 30), "Moderate")
        self.assertEqual(get_severity("HIGH", 31), "Severe")

    def test_every_crop_balanced_npk(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop):
                result = self._recommend(crop, target["N"], target["P"], target["K"])
                analysis = self._analysis_map(result)
                self.assertEqual(analysis["N"]["status"], "BALANCED")
                self.assertEqual(analysis["P"]["status"], "BALANCED")
                self.assertEqual(analysis["K"]["status"], "BALANCED")
                self.assertEqual(result.data["overall_status"], "balanced")

    def test_every_crop_low_and_high_nitrogen(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop, status="low_n"):
                result = self._recommend(
                    crop,
                    target["N"] - self.tolerance - 1,
                    target["P"],
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["N"]["status"], "LOW")

            with self.subTest(crop=crop, status="high_n"):
                result = self._recommend(
                    crop,
                    target["N"] + self.tolerance + 1,
                    target["P"],
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["N"]["status"], "HIGH")

    def test_every_crop_low_and_high_phosphorous(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop, status="low_p"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"] - self.tolerance - 1,
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["P"]["status"], "LOW")

            with self.subTest(crop=crop, status="high_p"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"] + self.tolerance + 1,
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["P"]["status"], "HIGH")

    def test_every_crop_low_and_high_potassium(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop, status="low_k"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"],
                    target["K"] - self.tolerance - 1,
                )
                self.assertEqual(self._analysis_map(result)["K"]["status"], "LOW")

            with self.subTest(crop=crop, status="high_k"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"],
                    target["K"] + self.tolerance + 1,
                )
                self.assertEqual(self._analysis_map(result)["K"]["status"], "HIGH")

    def test_rice_near_target_values_are_balanced(self) -> None:
        result = self._recommend("rice", 90, 42, 43)
        analysis = self._analysis_map(result)
        self.assertEqual(analysis["N"]["status"], "BALANCED")
        self.assertEqual(analysis["P"]["status"], "BALANCED")
        self.assertEqual(analysis["K"]["status"], "BALANCED")
        self.assertEqual(result.data["overall_status"], "balanced")

    def test_rice_low_nitrogen_recommends_increasing_nitrogen(self) -> None:
        result = self._recommend("rice", 30, 42, 43)
        analysis = self._analysis_map(result)
        sections = self._section_map(result)
        self.assertEqual(analysis["N"]["status"], "LOW")
        self.assertEqual(analysis["P"]["status"], "BALANCED")
        self.assertEqual(analysis["K"]["status"], "BALANCED")
        self.assertIn("Apply Urea in split doses.", sections["N"]["items"])
        self.assertNotIn("Sawdust", " ".join(sections["N"]["items"]))
        self.assertNotIn("Sugar", " ".join(sections["N"]["items"]))

    def test_rice_high_nitrogen_recommends_reducing_nitrogen(self) -> None:
        result = self._recommend("rice", 120, 42, 43)
        analysis = self._analysis_map(result)
        sections = self._section_map(result)
        self.assertEqual(analysis["N"]["status"], "HIGH")
        self.assertEqual(analysis["P"]["status"], "BALANCED")
        self.assertEqual(analysis["K"]["status"], "BALANCED")
        self.assertIn("Stop applying urea and nitrogen-rich fertilizers.", sections["N"]["items"])
        self.assertNotIn("Apply Urea", " ".join(sections["N"]["items"]))
        self.assertNotIn("coffee grounds as fertilizer", " ".join(sections["N"]["items"]).lower())

    def test_rice_multiple_deficiencies(self) -> None:
        result = self._recommend("rice", 30, 15, 20)
        analysis = self._analysis_map(result)
        self.assertEqual(analysis["N"]["status"], "LOW")
        self.assertEqual(analysis["P"]["status"], "LOW")
        self.assertEqual(analysis["K"]["status"], "LOW")

    def test_rice_multiple_excesses(self) -> None:
        result = self._recommend("rice", 140, 90, 95)
        analysis = self._analysis_map(result)
        self.assertEqual(analysis["N"]["status"], "HIGH")
        self.assertEqual(analysis["P"]["status"], "HIGH")
        self.assertEqual(analysis["K"]["status"], "HIGH")

    def test_high_phosphorous_does_not_recommend_phosphorous_sources(self) -> None:
        result = self._recommend("rice", 80, 90, 40)
        items = " ".join(self._section_map(result)["P"]["items"])
        self.assertNotIn("Apply DAP", items)
        self.assertNotIn("Apply SSP", items)
        self.assertNotIn("Apply rock phosphate", items)
        self.assertNotIn("Use bone meal", items)

    def test_high_potassium_does_not_recommend_potassium_sources(self) -> None:
        result = self._recommend("rice", 80, 40, 95)
        items = " ".join(self._section_map(result)["K"]["items"])
        self.assertNotIn("Apply Muriate of Potash", items)
        self.assertNotIn("Apply Sulphate of Potash", items)
        self.assertNotIn("Use wood ash", items)

    def test_invalid_input_validation(self) -> None:
        result = self.service.parse_form(
            {
                "cropname": "",
                "nitrogen": "",
                "phosphorous": "-1",
                "pottasium": "1001",
            }
        )
        self.assertIsInstance(result, ServiceResult)
        self.assertEqual(result.status, "validation_error")
        self.assertTrue(any("Crop selection is required" in error for error in result.errors))
        self.assertTrue(any("Nitrogen must be a whole number" in error for error in result.errors))
        self.assertTrue(any("Phosphorous must be between 0 and 1000" in error for error in result.errors))
        self.assertTrue(any("Potassium must be between 0 and 1000" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()
