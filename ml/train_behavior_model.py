from __future__ import annotations

from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import FULL_FEATURE_COLUMNS, TOP20_FEATURE_COLUMNS
from backend.app.services.behavior_service import generate_pseudo_behavior_labels


DATA_DIR = PROJECT_ROOT / "data" / "samples"
MODELS_DIR = PROJECT_ROOT / "models"
MODEL_TARGETS = {
    "top20": {
        "path": MODELS_DIR / "botnet_behavior_rf_top20.pkl",
        "features": list(TOP20_FEATURE_COLUMNS),
    },
    "full57": {
        "path": MODELS_DIR / "botnet_behavior_rf_full57.pkl",
        "features": list(FULL_FEATURE_COLUMNS),
    },
}


def load_attack_data() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "CTU13_Attack_Traffic.csv")


def train_scheme(attack_df: pd.DataFrame, scheme_key: str, selected_features: list[str], output_path: Path) -> None:
    features = attack_df[selected_features].copy()
    labels = generate_pseudo_behavior_labels(features)

    X_train, X_test, y_train, y_test = train_test_split(
        features,
        labels,
        test_size=0.25,
        random_state=42,
        stratify=labels,
    )

    model = RandomForestClassifier(
        n_estimators=240,
        max_depth=None,
        random_state=42,
        n_jobs=1,
    )
    model.fit(X_train, y_train)

    predictions = model.predict(X_test)
    print(f"\n=== behavior scheme: {scheme_key} ({len(selected_features)} features) ===")
    print(classification_report(y_test, predictions, digits=4))

    joblib.dump(model, output_path)
    print(f"saved: {output_path}")


def train_and_save() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    attack_df = load_attack_data()
    for scheme_key, config in MODEL_TARGETS.items():
        train_scheme(
            attack_df=attack_df,
            scheme_key=scheme_key,
            selected_features=list(config["features"]),
            output_path=Path(config["path"]),
        )


if __name__ == "__main__":
    train_and_save()
