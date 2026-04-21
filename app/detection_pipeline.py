from __future__ import annotations

import io
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd


FEATURE_COLUMNS: List[str] = [
    "Flow Duration",
    "Tot Fwd Pkts",
    "Tot Bwd Pkts",
    "TotLen Fwd Pkts",
    "TotLen Bwd Pkts",
    "Fwd Pkt Len Max",
    "Fwd Pkt Len Min",
    "Fwd Pkt Len Mean",
    "Fwd Pkt Len Std",
    "Bwd Pkt Len Max",
    "Bwd Pkt Len Min",
    "Bwd Pkt Len Mean",
    "Bwd Pkt Len Std",
    "Flow Byts/s",
    "Flow Pkts/s",
    "Flow IAT Mean",
    "Flow IAT Std",
    "Flow IAT Max",
    "Flow IAT Min",
    "Fwd IAT Tot",
    "Fwd IAT Mean",
    "Fwd IAT Std",
    "Fwd IAT Max",
    "Fwd IAT Min",
    "Bwd IAT Tot",
    "Bwd IAT Mean",
    "Bwd IAT Std",
    "Bwd IAT Max",
    "Bwd IAT Min",
    "Bwd PSH Flags",
    "Fwd Header Len",
    "Bwd Header Len",
    "Fwd Pkts/s",
    "Bwd Pkts/s",
    "Pkt Len Min",
    "Pkt Len Max",
    "Pkt Len Mean",
    "Pkt Len Std",
    "Pkt Len Var",
    "FIN Flag Cnt",
    "SYN Flag Cnt",
    "RST Flag Cnt",
    "ACK Flag Cnt",
    "Down/Up Ratio",
    "Pkt Size Avg",
    "Fwd Seg Size Avg",
    "Bwd Seg Size Avg",
    "Init Bwd Win Byts",
    "Fwd Act Data Pkts",
    "Active Mean",
    "Active Std",
    "Active Max",
    "Active Min",
    "Idle Mean",
    "Idle Std",
    "Idle Max",
    "Idle Min",
]

SOURCE_IP_CANDIDATES = [
    "Src IP",
    "SrcIP",
    "Source IP",
    "SourceIP",
    "src_ip",
    "source_ip",
]

ATTACK_TYPE_CANDIDATES = [
    "Attack Type",
    "attack_type",
    "LabelName",
    "Traffic Type",
]

LABEL_CANDIDATES = ["Label", "label", "Class", "class", "Target", "target"]


def _normalize_name(name: str) -> str:
    return "".join(ch.lower() for ch in str(name) if ch.isalnum())


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = {col: str(col).replace("\ufeff", "").strip() for col in df.columns}
    return df.rename(columns=cleaned)


def load_model(model_path: Path):
    if not model_path.exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")
    return joblib.load(model_path)


def read_traffic_file(uploaded_file) -> pd.DataFrame:
    raw = uploaded_file.getvalue()
    suffix = Path(uploaded_file.name).suffix.lower()

    if suffix not in {".csv", ".txt"}:
        raise ValueError("Only CSV/TXT traffic files are supported.")

    parse_errors: List[str] = []
    for encoding in ("utf-8-sig", "utf-8", "gbk", "latin1"):
        try:
            df = pd.read_csv(io.BytesIO(raw), encoding=encoding)
            return _standardize_columns(df)
        except Exception as exc:  # noqa: BLE001
            parse_errors.append(f"{encoding}: {exc}")

    raise ValueError("Failed to parse uploaded file.\n" + "\n".join(parse_errors))


def _find_first_matching_column(columns: List[str], candidates: List[str]) -> Optional[str]:
    normalized_to_original = {_normalize_name(col): col for col in columns}
    for cand in candidates:
        key = _normalize_name(cand)
        if key in normalized_to_original:
            return normalized_to_original[key]
    return None


def prepare_features(df_raw: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, object]]:
    df = _standardize_columns(df_raw).copy()
    normalized_to_original = {_normalize_name(col): col for col in df.columns}

    mapped_features: Dict[str, str] = {}
    missing_standard_features: List[str] = []
    for expected in FEATURE_COLUMNS:
        found = normalized_to_original.get(_normalize_name(expected))
        if found:
            mapped_features[expected] = found
        else:
            missing_standard_features.append(expected)

    excluded = set()
    for col in LABEL_CANDIDATES + SOURCE_IP_CANDIDATES + ATTACK_TYPE_CANDIDATES:
        found = normalized_to_original.get(_normalize_name(col))
        if found:
            excluded.add(found)

    if len(mapped_features) == len(FEATURE_COLUMNS):
        ordered_cols = [mapped_features[name] for name in FEATURE_COLUMNS]
        features = df[ordered_cols].copy()
        features.columns = FEATURE_COLUMNS
        strategy = "named-57-feature-alignment"
    else:
        numeric_proxy = df.apply(pd.to_numeric, errors="coerce")
        numeric_candidates = [
            col
            for col in numeric_proxy.columns
            if col not in excluded and numeric_proxy[col].notna().sum() > 0
        ]

        if len(numeric_candidates) < len(FEATURE_COLUMNS):
            raise ValueError(
                f"Not enough numeric columns for inference. "
                f"Need {len(FEATURE_COLUMNS)}, found {len(numeric_candidates)}."
            )

        ordered_cols = numeric_candidates[: len(FEATURE_COLUMNS)]
        features = numeric_proxy[ordered_cols].copy()
        features.columns = FEATURE_COLUMNS
        strategy = "first-57-numeric-columns-fallback"

    features = features.apply(pd.to_numeric, errors="coerce")
    nan_before = int(features.isna().sum().sum())

    # Median fill keeps distribution closer to raw traffic compared with zero-fill.
    features = features.fillna(features.median(numeric_only=True))
    features = features.fillna(0.0)
    nan_after = int(features.isna().sum().sum())

    report = {
        "strategy": strategy,
        "matched_standard_features": len(mapped_features),
        "missing_standard_features": missing_standard_features,
        "nan_before_fill": nan_before,
        "nan_after_fill": nan_after,
        "used_feature_count": features.shape[1],
    }
    return features, report


def _get_label_and_probabilities(model, feature_array: np.ndarray):
    prediction = np.asarray(model.predict(feature_array))
    probabilities = None
    if hasattr(model, "predict_proba"):
        probabilities = np.asarray(model.predict_proba(feature_array))
    classes = list(getattr(model, "classes_", [0, 1]))
    return prediction, probabilities, classes


def _resolve_attack_class(classes: List[object]) -> object:
    priority = {"1", "attack", "malicious", "botnet"}
    for cls in classes:
        if str(cls).strip().lower() in priority:
            return cls
    return classes[-1]


def run_detection(df_raw: pd.DataFrame, model) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, object]]:
    features, extract_report = prepare_features(df_raw)
    feature_array = features.to_numpy(dtype=float)

    pred, proba, classes = _get_label_and_probabilities(model, feature_array)
    attack_class = _resolve_attack_class(classes)
    attack_mask = np.array([str(v) == str(attack_class) for v in pred])

    if proba is not None and proba.shape[1] == len(classes):
        class_to_idx = {str(c): idx for idx, c in enumerate(classes)}
        attack_idx = class_to_idx[str(attack_class)]
        attack_probability = proba[:, attack_idx]
        confidence = proba.max(axis=1)
    else:
        attack_probability = attack_mask.astype(float)
        confidence = np.where(attack_mask, 1.0, 0.8)

    src_col = _find_first_matching_column(list(df_raw.columns), SOURCE_IP_CANDIDATES)
    if src_col:
        source_ip = df_raw[src_col].fillna("Unknown").astype(str).str.strip()
        source_ip_available = True
    else:
        source_ip = pd.Series(
            [f"Flow-{idx + 1}" for idx in range(len(df_raw))], index=df_raw.index
        )
        source_ip_available = False

    attack_type_col = _find_first_matching_column(list(df_raw.columns), ATTACK_TYPE_CANDIDATES)
    if attack_type_col:
        attack_type_raw = df_raw[attack_type_col].fillna("Botnet Attack").astype(str).str.strip()
    else:
        attack_type_raw = pd.Series(["Botnet Attack"] * len(df_raw), index=df_raw.index)

    attack_type = np.where(attack_mask, attack_type_raw, "Normal Traffic")
    label = np.where(attack_mask, "Attack Traffic", "Normal Traffic")

    result = pd.DataFrame(
        {
            "sample_id": np.arange(1, len(df_raw) + 1),
            "source_ip": source_ip,
            "prediction_raw": pred,
            "prediction_label": label,
            "is_attack": attack_mask,
            "attack_type": attack_type,
            "confidence": confidence,
            "attack_probability": attack_probability,
            "normal_probability": 1.0 - attack_probability,
        }
    )

    report = {
        **extract_report,
        "rows": len(df_raw),
        "attack_rows": int(result["is_attack"].sum()),
        "normal_rows": int((~result["is_attack"]).sum()),
        "source_ip_available": source_ip_available,
        "source_ip_column": src_col,
    }
    return result, features, report
