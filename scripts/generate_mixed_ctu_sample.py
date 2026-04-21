from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import SAMPLES_DIR  # noqa: E402
from backend.app.services.behavior_service import resolve_behavior_predictions  # noqa: E402
from backend.app.services.feature_service import prepare_feature_frame  # noqa: E402
from backend.app.services.model_service import load_model, resolve_attack_probability  # noqa: E402

ATTACK_FILENAME = "CTU13_Attack_Traffic.csv"
NORMAL_FILENAME = "CTU13_Normal_Traffic.csv"
OUTPUT_FILENAME = "CTU13_Mixed_Typical_Traffic.csv"
FEATURE_SCHEME = "top20"
DETECTION_MODEL_KEY = "random_forest"
SEED = 20260419
ATTACK_PER_BEHAVIOR = 240
NORMAL_SAMPLE_SIZE = 640
ATTACK_PROBABILITY_POOL_FACTOR = 3
NORMAL_POOL_FACTOR = 3


def select_typical_rows(frame: pd.DataFrame, score_column: str, target_size: int, rng: np.random.Generator) -> pd.DataFrame:
    if frame.empty or target_size <= 0:
        return frame.iloc[0:0].copy()
    ordered = frame.sort_values(score_column, ascending=False).reset_index(drop=True)
    pool_size = min(len(ordered), max(target_size * ATTACK_PROBABILITY_POOL_FACTOR, target_size))
    pool = ordered.iloc[:pool_size].copy()
    if len(pool) <= target_size:
        return pool.copy()
    chosen = rng.choice(pool.index.to_numpy(), size=target_size, replace=False)
    return pool.loc[np.sort(chosen)].copy()


def build_mixed_sample() -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(SEED)
    attack_df = pd.read_csv(SAMPLES_DIR / ATTACK_FILENAME, low_memory=False)
    normal_df = pd.read_csv(SAMPLES_DIR / NORMAL_FILENAME, low_memory=False)

    attack_features, _ = prepare_feature_frame(attack_df, FEATURE_SCHEME)
    behavior_labels, behavior_source = resolve_behavior_predictions(attack_features)
    detector = load_model(DETECTION_MODEL_KEY)
    attack_probabilities = resolve_attack_probability(detector, attack_features)

    attack_working = attack_df.copy()
    attack_working["_behavior_type"] = behavior_labels.values
    attack_working["_attack_probability"] = attack_probabilities

    selected_attack_parts: list[pd.DataFrame] = []
    behavior_counts = behavior_labels.value_counts().sort_values(ascending=False)
    for behavior_name in behavior_counts.index:
        behavior_frame = attack_working[attack_working["_behavior_type"] == behavior_name].copy()
        selected = select_typical_rows(
            behavior_frame,
            "_attack_probability",
            min(ATTACK_PER_BEHAVIOR, len(behavior_frame)),
            rng,
        )
        selected_attack_parts.append(selected)

    selected_attack = pd.concat(selected_attack_parts, ignore_index=True)

    normal_features, _ = prepare_feature_frame(normal_df, FEATURE_SCHEME)
    normal_probabilities = resolve_attack_probability(detector, normal_features)
    normal_working = normal_df.copy()
    normal_working["_normal_confidence"] = 1.0 - normal_probabilities
    normal_ordered = normal_working.sort_values("_normal_confidence", ascending=False).reset_index(drop=True)
    normal_pool_size = min(len(normal_ordered), max(NORMAL_SAMPLE_SIZE * NORMAL_POOL_FACTOR, NORMAL_SAMPLE_SIZE))
    normal_pool = normal_ordered.iloc[:normal_pool_size].copy()
    if len(normal_pool) > NORMAL_SAMPLE_SIZE:
        chosen_normal = rng.choice(normal_pool.index.to_numpy(), size=NORMAL_SAMPLE_SIZE, replace=False)
        selected_normal = normal_pool.loc[np.sort(chosen_normal)].copy()
    else:
        selected_normal = normal_pool.copy()

    mixed = pd.concat([selected_attack, selected_normal], ignore_index=True)
    mixed = mixed.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    mixed = mixed.drop(columns=["_behavior_type", "_attack_probability", "_normal_confidence"], errors="ignore")

    summary = selected_attack["_behavior_type"].value_counts().sort_index()
    print(f"behavior source: {behavior_source}")
    print("selected attack behavior counts:")
    print(summary.to_string())
    print(f"attack rows: {len(selected_attack)}")
    print(f"normal rows: {len(selected_normal)}")
    print(f"mixed rows: {len(mixed)}")
    return mixed, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a mixed CTU sample with normal and multi-behavior attack traffic.")
    parser.add_argument("--dry-run", action="store_true", help="Only show the sampling summary without writing the CSV file.")
    args = parser.parse_args()

    mixed, _ = build_mixed_sample()
    if args.dry_run:
      print("dry-run enabled, no file written.")
      return

    output_path = SAMPLES_DIR / OUTPUT_FILENAME
    output_path.parent.mkdir(parents=True, exist_ok=True)
    mixed.to_csv(output_path, index=False)
    print(f"written: {output_path}")


if __name__ == "__main__":
    main()
