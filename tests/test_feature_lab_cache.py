from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import FULL_FEATURE_COLUMNS
from backend.app.services import feature_lab_service


class FeatureLabCacheTests(unittest.TestCase):
    def test_repeated_scheme_evaluation_uses_cached_model_results(self) -> None:
        counter = {"fits": 0}

        class CountingModel:
            def fit(self, X, y):
                counter["fits"] += 1
                self.feature_importances_ = np.linspace(0.9, 0.1, num=X.shape[1], dtype=float)
                return self

            def predict(self, X):
                return np.zeros(len(X), dtype=int)

        rows = 20
        features = pd.DataFrame(
            {
                column: np.linspace(index, index + 1, rows)
                for index, column in enumerate(FULL_FEATURE_COLUMNS)
            }
        )
        labels = pd.Series([0, 1] * (rows // 2))

        feature_lab_service.clear_feature_lab_runtime_caches()
        with patch.object(feature_lab_service, "_load_lab_dataset", return_value=(features, labels)):
            with patch.object(
                feature_lab_service,
                "_experiment_builders",
                return_value={
                    "lr": ("LR", lambda: CountingModel()),
                    "rf": ("RF", lambda: CountingModel()),
                },
            ):
                selected = tuple(FULL_FEATURE_COLUMNS[:5])
                first = feature_lab_service._evaluate_scheme_core("binary", selected)
                second = feature_lab_service._evaluate_scheme_core("binary", selected)

        self.assertEqual(counter["fits"], 2)
        self.assertEqual(first, second)
        feature_lab_service.clear_feature_lab_runtime_caches()


if __name__ == "__main__":
    unittest.main()
