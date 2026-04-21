from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

import joblib
import pandas as pd

from ..core.behavior_catalog import BEHAVIOR_LABELS
from ..core.config import FULL_FEATURE_COLUMNS, MODELS_DIR, TOP20_FEATURE_COLUMNS

BEHAVIOR_MODEL_SPECS = [
    {
        "key": "full57",
        "path": MODELS_DIR / "botnet_behavior_rf_full57.pkl",
        "name": "Random Forest (Full57 pseudo-label)",
        "features": list(FULL_FEATURE_COLUMNS),
    },
    {
        "key": "top20",
        "path": MODELS_DIR / "botnet_behavior_rf_top20.pkl",
        "name": "Random Forest (Top20 pseudo-label)",
        "features": list(TOP20_FEATURE_COLUMNS),
    },
]


def compute_behavior_thresholds(feature_df: pd.DataFrame) -> dict[str, float]:
    return {
        "syn_high": float(feature_df["SYN Flag Cnt"].quantile(0.75)) if "SYN Flag Cnt" in feature_df else 1.0,
        "pkt_rate_high": float(feature_df["Flow Pkts/s"].quantile(0.75)) if "Flow Pkts/s" in feature_df else 100.0,
        "fwd_rate_high": float(feature_df["Fwd Pkts/s"].quantile(0.75)) if "Fwd Pkts/s" in feature_df else 100.0,
        "duration_low": float(feature_df["Flow Duration"].quantile(0.25)) if "Flow Duration" in feature_df else 10.0,
        "bytes_rate_high": float(feature_df["Flow Byts/s"].quantile(0.75)) if "Flow Byts/s" in feature_df else 1024.0,
        "fwd_bytes_high": float(feature_df["TotLen Fwd Pkts"].quantile(0.75)) if "TotLen Fwd Pkts" in feature_df else 1500.0,
        "iat_high": float(feature_df["Flow IAT Mean"].quantile(0.75)) if "Flow IAT Mean" in feature_df else 10000.0,
    }


def infer_behavior_from_row(row: pd.Series, thresholds: dict[str, float]) -> str:
    syn_count = float(row.get("SYN Flag Cnt", 0.0))
    flow_pkts = float(row.get("Flow Pkts/s", 0.0))
    fwd_pkts = float(row.get("Fwd Pkts/s", 0.0))
    duration = float(row.get("Flow Duration", 0.0))
    bytes_rate = float(row.get("Flow Byts/s", 0.0))
    iat_mean = float(row.get("Flow IAT Mean", 0.0))
    total_fwd_bytes = float(row.get("TotLen Fwd Pkts", 0.0))

    if syn_count >= thresholds["syn_high"] and flow_pkts >= thresholds["pkt_rate_high"]:
        return "DDoS/拒绝服务"
    if duration <= thresholds["duration_low"] and fwd_pkts >= thresholds["fwd_rate_high"]:
        return "扫描探测"
    if bytes_rate >= thresholds["bytes_rate_high"] or total_fwd_bytes >= thresholds["fwd_bytes_high"]:
        return "下载/传播"
    if iat_mean >= thresholds["iat_high"]:
        return "C&C通信"
    return "垃圾邮件/异常会话"


def generate_pseudo_behavior_labels(feature_df: pd.DataFrame) -> pd.Series:
    thresholds = compute_behavior_thresholds(feature_df)
    labels = feature_df.apply(lambda row: infer_behavior_from_row(row, thresholds), axis=1)
    return labels.astype(str)


@lru_cache(maxsize=4)
def _load_behavior_model_by_key(model_key: str):
    matched = next((spec for spec in BEHAVIOR_MODEL_SPECS if str(spec["key"]) == model_key), None)
    if matched is None:
        return None
    model_path = Path(matched["path"])
    if not model_path.exists():
        return None
    return {
        "spec": matched,
        "model": joblib.load(model_path),
    }


def load_behavior_model():
    for spec in BEHAVIOR_MODEL_SPECS:
        loaded = _load_behavior_model_by_key(str(spec["key"]))
        if loaded is not None:
            return loaded
    return None


def select_behavior_model_for_frame(feature_df: pd.DataFrame):
    for spec in BEHAVIOR_MODEL_SPECS:
        candidate_features = list(spec["features"])
        if any(name not in feature_df.columns for name in candidate_features):
            continue
        loaded = _load_behavior_model_by_key(str(spec["key"]))
        if loaded is not None:
            return loaded
    return None


def behavior_model_available() -> bool:
    return load_behavior_model() is not None


def get_behavior_model_name() -> str:
    loaded = load_behavior_model()
    if loaded is None:
        return "Unavailable"
    return str(loaded["spec"]["name"])


def predict_behavior_with_model(feature_df: pd.DataFrame) -> Optional[pd.Series]:
    if feature_df.empty:
        return None

    loaded = select_behavior_model_for_frame(feature_df)
    if loaded is None:
        return None

    model = loaded["model"]
    selected_features = list(loaded["spec"]["features"])
    model_frame = feature_df[selected_features].copy()
    predicted = model.predict(model_frame)
    return pd.Series(predicted, index=feature_df.index, dtype=str)


def resolve_behavior_predictions(feature_df: pd.DataFrame) -> Tuple[pd.Series, str]:
    model_prediction = predict_behavior_with_model(feature_df)
    if model_prediction is not None:
        loaded = select_behavior_model_for_frame(feature_df)
        model_key = str(loaded["spec"]["key"]) if loaded is not None else "unknown"
        return model_prediction, f"behavior-model-{model_key}"
    return generate_pseudo_behavior_labels(feature_df), "rule-fallback"
