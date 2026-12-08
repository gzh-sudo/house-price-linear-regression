from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from regression import (  # noqa: E402
    build_training_response,
    load_house_records,
    predict_price,
    prepare_dataset,
    regression_metrics,
    regression_step,
)


class RegressionMathTests(unittest.TestCase):
    def test_one_gradient_step(self) -> None:
        w, b = regression_step([1.0, 2.0], [2.0, 4.0], 0.0, 0.0, 0.1)
        self.assertAlmostEqual(w, 0.5)
        self.assertAlmostEqual(b, 0.3)

    def test_metrics(self) -> None:
        metrics = regression_metrics([2.0, 4.0], [2.0, 4.0])
        self.assertEqual(metrics["mse"], 0.0)
        self.assertEqual(metrics["r2"], 1.0)

    def test_constant_target_has_undefined_r2(self) -> None:
        metrics = regression_metrics([3.0, 3.0], [2.0, 4.0])
        self.assertIsNone(metrics["r2"])


class HouseDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.houses = load_house_records(ROOT / "data.json")

    def test_missing_area_uses_training_median(self) -> None:
        dataset = prepare_dataset(self.houses, drop_typo=True)
        self.assertAlmostEqual(dataset["median_area"], 98.1)
        imputed = [row for row in dataset["rows"] if row["imputed"]]
        self.assertEqual(len(imputed), 1)
        self.assertEqual(
            imputed[0]["area"],
            dataset["median_area"],
        )
        self.assertFalse(imputed[0]["excluded"])

    def test_default_experiment_matches_reference_metrics(self) -> None:
        result = build_training_response(
            self.houses,
            learning_rate=0.18,
            updates=25,
            drop_typo=True,
        )
        final = result["history"][-1]
        self.assertAlmostEqual(final["w"], 0.72938, places=5)
        self.assertAlmostEqual(final["b"], 2.36083, places=5)
        self.assertAlmostEqual(final["train_mse_scaled"], 0.01847, places=5)
        self.assertAlmostEqual(final["test_mse"], 58.908, places=3)
        self.assertAlmostEqual(final["test_r2"], 0.99083, places=5)
        self.assertEqual(result["dataset"]["counts"]["train"], 23)
        self.assertEqual(result["dataset"]["counts"]["test"], 6)
        self.assertEqual(result["dataset"]["counts"]["excluded"], 1)

    def test_typo_toggle_changes_training_pool(self) -> None:
        including_outlier = prepare_dataset(self.houses, drop_typo=False)
        self.assertEqual(including_outlier["counts"]["train"], 24)
        self.assertEqual(including_outlier["counts"]["excluded"], 0)

    def test_prediction_uses_original_price_unit(self) -> None:
        result = build_training_response(self.houses)
        dataset = prepare_dataset(self.houses)
        final = result["history"][-1]
        prediction = predict_price(98, final["w"], final["b"], dataset)
        self.assertAlmostEqual(prediction, 232.8, delta=0.2)


if __name__ == "__main__":
    unittest.main()
