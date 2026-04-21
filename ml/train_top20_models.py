from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.app.core.config import TOP20_FEATURE_COLUMNS


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "samples"
MODELS_DIR = PROJECT_ROOT / "models"


def load_training_data() -> tuple[pd.DataFrame, pd.Series]:
    attack = pd.read_csv(DATA_DIR / "CTU13_Attack_Traffic.csv")
    normal = pd.read_csv(DATA_DIR / "CTU13_Normal_Traffic.csv")
    dataset = pd.concat([attack, normal], axis=0).sample(frac=1, random_state=42).reset_index(drop=True)
    X = dataset[TOP20_FEATURE_COLUMNS].copy()
    y = dataset["Label"].astype(int)
    return X, y


def train_and_save() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    X, y = load_training_data()
    X_train, _, y_train, _ = train_test_split(
        X,
        y,
        test_size=0.3,
        random_state=42,
        stratify=y,
    )

    models = {
        "botnet_lr_top20.pkl": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", LogisticRegression(max_iter=1000)),
            ]
        ),
        "botnet_rf_top20.pkl": RandomForestClassifier(n_estimators=200, random_state=42),
    }

    for filename, model in models.items():
        model.fit(X_train, y_train)
        joblib.dump(model, MODELS_DIR / filename)
        print(f"saved: {MODELS_DIR / filename}")


if __name__ == "__main__":
    train_and_save()
