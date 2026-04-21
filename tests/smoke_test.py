from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "app"))

from detection_pipeline import run_detection


class MockModel:
    classes_ = np.array([0, 1])

    def predict(self, x):
        threshold = np.median(x[:, 0])
        return (x[:, 0] >= threshold).astype(int)

    def predict_proba(self, x):
        values = x[:, 0].astype(float)
        min_value = float(np.min(values))
        max_value = float(np.max(values))
        scale = (max_value - min_value) if (max_value - min_value) != 0 else 1.0
        attack_prob = np.clip((values - min_value) / scale, 0.0, 1.0)
        normal_prob = 1.0 - attack_prob
        return np.vstack([normal_prob, attack_prob]).T


def main():
    sample_path = PROJECT_ROOT / "data" / "samples" / "CTU13_Attack_Traffic.csv"
    sample_df = pd.read_csv(sample_path).head(30)

    result_df, feature_df, report = run_detection(sample_df, MockModel())

    assert len(result_df) == len(sample_df), "Result row count mismatch."
    assert feature_df.shape[1] == 57, "Feature count should be 57."
    assert report["used_feature_count"] == 57, "Extraction report feature count mismatch."
    assert "source_ip" in result_df.columns, "Result must include source_ip column."
    assert "attack_type" in result_df.columns, "Result must include attack_type column."

    print("Smoke test passed.")
    print(f"Rows: {len(result_df)}, Attack rows: {int(result_df['is_attack'].sum())}")


if __name__ == "__main__":
    main()
