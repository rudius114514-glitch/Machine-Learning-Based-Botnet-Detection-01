from __future__ import annotations

import io
from typing import Optional

import pandas as pd

from ..core.config import FEATURE_SCHEMES

MAX_UPLOAD_SIZE_BYTES = 32 * 1024 * 1024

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
    "Traffic Type",
    "Behavior",
]

FAMILY_CANDIDATES = [
    "Family",
    "family",
    "Botnet Family",
    "Scenario",
    "scenario",
]

SCENARIO_CANDIDATES = [
    "Scenario",
    "scenario",
    "Scenario ID",
    "scenario_id",
    "CTU Scenario",
    "ctu_scenario",
]


def normalize_name(name: str) -> str:
    return "".join(ch.lower() for ch in str(name) if ch.isalnum())


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = {col: str(col).replace("\ufeff", "").strip() for col in df.columns}
    return df.rename(columns=cleaned)


def read_traffic_bytes(raw: bytes, filename: str) -> pd.DataFrame:
    suffix = filename.lower().rsplit(".", maxsplit=1)[-1] if "." in filename else ""
    if suffix not in {"csv", "txt"}:
        raise ValueError("Only CSV and TXT traffic files are supported.")
    if len(raw) > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError("Uploaded file is too large. Please keep traffic files within 32 MB.")

    parse_errors: list[str] = []
    for encoding in ("utf-8-sig", "gbk"):
        try:
            df = pd.read_csv(io.BytesIO(raw), encoding=encoding, low_memory=False)
            return standardize_columns(df)
        except Exception as exc:  # noqa: BLE001
            parse_errors.append(f"{encoding}: {exc}")

    raise ValueError("Failed to parse uploaded file.\n" + "\n".join(parse_errors))


def resolve_feature_scheme(feature_scheme: str) -> list[str]:
    if feature_scheme not in FEATURE_SCHEMES:
        raise ValueError(f"Unsupported feature scheme: {feature_scheme}")
    return FEATURE_SCHEMES[feature_scheme]["features"]


def find_first_matching_column(columns: list[str], candidates: list[str]) -> Optional[str]:
    normalized_to_original = {normalize_name(col): col for col in columns}
    for candidate in candidates:
        key = normalize_name(candidate)
        if key in normalized_to_original:
            return normalized_to_original[key]
    return None


def prepare_feature_frame(
    df_raw: pd.DataFrame,
    feature_scheme: str,
) -> tuple[pd.DataFrame, dict[str, object]]:
    df = standardize_columns(df_raw).copy()
    feature_names = resolve_feature_scheme(feature_scheme)
    normalized_to_original = {normalize_name(col): col for col in df.columns}

    mapped_features: dict[str, str] = {}
    missing_features: list[str] = []
    for expected in feature_names:
        found = normalized_to_original.get(normalize_name(expected))
        if found:
            mapped_features[expected] = found
        else:
            missing_features.append(expected)

    if missing_features:
        raise ValueError(
            f"Missing required features for scheme '{feature_scheme}': "
            + ", ".join(missing_features)
        )

    ordered_cols = [mapped_features[name] for name in feature_names]
    feature_df = df[ordered_cols].copy()
    feature_df.columns = feature_names
    feature_df = feature_df.apply(pd.to_numeric, errors="coerce")

    nan_before = int(feature_df.isna().sum().sum())
    feature_df = feature_df.fillna(feature_df.median(numeric_only=True))
    feature_df = feature_df.fillna(0.0)
    nan_after = int(feature_df.isna().sum().sum())

    report = {
        "strategy": f"named-{feature_scheme}-alignment",
        "matched_feature_count": len(feature_names),
        "used_feature_count": feature_df.shape[1],
        "missing_features": missing_features,
        "nan_before_fill": nan_before,
        "nan_after_fill": nan_after,
    }
    return feature_df, report
