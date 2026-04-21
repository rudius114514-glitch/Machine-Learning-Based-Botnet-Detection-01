from __future__ import annotations

from pathlib import Path
import sys

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import FULL_FEATURE_COLUMNS

DATA_DIR = PROJECT_ROOT / "data" / "samples"
MODELS_DIR = PROJECT_ROOT / "models"


def load_training_data() -> tuple[pd.DataFrame, pd.Series]:
    attack = pd.read_csv(DATA_DIR / "CTU13_Attack_Traffic_IP.csv")
    normal = pd.read_csv(DATA_DIR / "CTU13_Normal_Traffic_IP.csv")
    dataset = pd.concat([attack, normal], axis=0).sample(frac=1, random_state=42).reset_index(drop=True)
    X = dataset[FULL_FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.median(numeric_only=True)).fillna(0.0)
    y = dataset["Label"].astype(int)
    return X, y


def print_metrics(name: str, y_true: pd.Series, predictions: pd.Series) -> None:
    accuracy = accuracy_score(y_true, predictions)
    precision = precision_score(y_true, predictions, zero_division=0)
    recall = recall_score(y_true, predictions, zero_division=0)
    f1 = f1_score(y_true, predictions, zero_division=0)
    print(
        f"{name}: accuracy={accuracy:.4f}, precision={precision:.4f}, recall={recall:.4f}, f1_score={f1:.4f}"
    )


def train_and_save() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    X, y = load_training_data()
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.3,
        random_state=42,
        stratify=y,
    )

    models = {
        "botnet_lr_full57.pkl": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("model", LogisticRegression(max_iter=1000)),
            ]
        ),
        "botnet_rf_full57.pkl": RandomForestClassifier(
            n_estimators=200,
            random_state=42,
            n_jobs=1,
        ),
    }

    for filename, model in models.items():
        model.fit(X_train, y_train)
        predictions = model.predict(X_test)
        print_metrics(filename, y_test, predictions)
        joblib.dump(model, MODELS_DIR / filename)
        print(f"saved: {MODELS_DIR / filename}")


if __name__ == "__main__":
    train_and_save()
