from __future__ import annotations

import json
from functools import lru_cache
from typing import Optional, Tuple

import numpy as np
import pandas as pd

from ..core.config import FULL_FEATURE_COLUMNS, MAPPINGS_DIR, SAMPLE_DATASETS, SAMPLES_DIR
from .behavior_service import (
    behavior_model_available,
    get_behavior_model_name,
    resolve_behavior_predictions,
)
from .ctu_mapping_service import resolve_ctu_behavior
from .feature_service import (
    ATTACK_TYPE_CANDIDATES,
    FAMILY_CANDIDATES,
    SCENARIO_CANDIDATES,
    SOURCE_IP_CANDIDATES,
    find_first_matching_column,
)


@lru_cache(maxsize=1)
def load_behavior_mapping() -> dict[str, object]:
    mapping_path = MAPPINGS_DIR / "ctu_behavior_mapping.json"
    if not mapping_path.exists():
        return {"keywords": []}
    return json.loads(mapping_path.read_text(encoding="utf-8"))


def resolve_source_ip(df_raw: pd.DataFrame) -> Tuple[pd.Series, bool, Optional[str]]:
    src_col = find_first_matching_column(list(df_raw.columns), SOURCE_IP_CANDIDATES)
    if src_col:
        return (
            df_raw[src_col].fillna("Unknown").astype(str).str.strip(),
            True,
            src_col,
        )
    return (
        pd.Series([f"Flow-{idx + 1}" for idx in range(len(df_raw))], index=df_raw.index),
        False,
        None,
    )


def resolve_existing_attack_type(df_raw: pd.DataFrame) -> pd.Series:
    col = find_first_matching_column(list(df_raw.columns), ATTACK_TYPE_CANDIDATES)
    if col:
        return df_raw[col].fillna("").astype(str).str.strip()
    return pd.Series([""] * len(df_raw), index=df_raw.index)


def resolve_existing_family(df_raw: pd.DataFrame) -> pd.Series:
    col = find_first_matching_column(list(df_raw.columns), FAMILY_CANDIDATES)
    if col:
        return df_raw[col].fillna("").astype(str).str.strip()
    return pd.Series([""] * len(df_raw), index=df_raw.index)


def resolve_existing_scenario(df_raw: pd.DataFrame) -> pd.Series:
    col = find_first_matching_column(list(df_raw.columns), SCENARIO_CANDIDATES)
    if col:
        return df_raw[col].fillna("").astype(str).str.strip()
    return pd.Series([""] * len(df_raw), index=df_raw.index)


def map_text_behavior(raw_value: str) -> Tuple[Optional[str], Optional[str]]:
    value = raw_value.strip().lower()
    if not value:
        return None, None

    for rule in load_behavior_mapping().get("keywords", []):
        keywords = rule.get("keywords", [])
        if any(keyword.lower() in value for keyword in keywords):
            return rule.get("behavior"), rule.get("family")
    return None, None


def build_confidence_band_summary(result_df: pd.DataFrame) -> list[dict[str, object]]:
    confidence_series = result_df["confidence"]
    bands = pd.Series(
        np.where(
            confidence_series >= 0.9,
            "高置信",
            np.where(confidence_series >= 0.7, "中置信", "低置信"),
        ),
        index=result_df.index,
    )
    return [
        {"name": str(name), "value": int(value)}
        for name, value in bands.value_counts().items()
    ]


@lru_cache(maxsize=1)
def _load_reference_feature_means() -> tuple[pd.Series, pd.Series]:
    attack = pd.read_csv(SAMPLES_DIR / SAMPLE_DATASETS["ctu13_attack"]["filename"], low_memory=False)
    normal = pd.read_csv(SAMPLES_DIR / SAMPLE_DATASETS["ctu13_normal"]["filename"], low_memory=False)
    attack_frame = attack[FULL_FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    normal_frame = normal[FULL_FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    attack_mean = attack_frame.mean(numeric_only=True).fillna(0.0)
    normal_mean = normal_frame.mean(numeric_only=True).fillna(0.0)
    return attack_mean, normal_mean


def build_feature_gap_summary(
    feature_df: pd.DataFrame,
    result_df: pd.DataFrame,
    top_n: int = 8,
) -> list[dict[str, object]]:
    aligned = feature_df.copy()
    aligned["is_attack"] = result_df["is_attack"].values

    attack_frame = aligned[aligned["is_attack"]].drop(columns=["is_attack"], errors="ignore")
    normal_frame = aligned[~aligned["is_attack"]].drop(columns=["is_attack"], errors="ignore")
    if attack_frame.empty and normal_frame.empty:
        return []

    reference_attack_mean, reference_normal_mean = _load_reference_feature_means()
    attack_mean = (
        attack_frame.mean(numeric_only=True)
        if not attack_frame.empty
        else reference_attack_mean.reindex(feature_df.columns).fillna(0.0)
    )
    normal_mean = (
        normal_frame.mean(numeric_only=True)
        if not normal_frame.empty
        else reference_normal_mean.reindex(feature_df.columns).fillna(0.0)
    )
    merged = pd.DataFrame({"attack_mean": attack_mean, "normal_mean": normal_mean}).fillna(0.0)
    if merged.empty:
        return []

    merged["gap"] = (merged["attack_mean"] - merged["normal_mean"]).abs()
    top_features = merged.sort_values("gap", ascending=False).head(top_n)
    return [
        {
            "feature": str(feature_name),
            "attack_mean": round(float(values["attack_mean"]), 4),
            "normal_mean": round(float(values["normal_mean"]), 4),
            "gap": round(float(values["gap"]), 4),
        }
        for feature_name, values in top_features.iterrows()
    ]


def build_analysis_highlights(
    result_df: pd.DataFrame,
    high_risk_threshold: float,
) -> tuple[list[dict[str, str]], list[str]]:
    warnings: list[str] = []
    attack_only = result_df[result_df["is_attack"]]
    attack_count = int(attack_only.shape[0])
    total_count = int(result_df.shape[0])
    attack_rate = round((attack_count / total_count) * 100, 2) if total_count else 0.0

    if attack_only.empty:
        dominant_behavior = "正常流量"
        dominant_family = "Normal"
        dominant_source_ip = "无"
    else:
        dominant_behavior = str(attack_only["behavior_type"].mode().iat[0])
        dominant_family = str(attack_only["family_label"].mode().iat[0])
        dominant_source_ip = str(attack_only["source_ip"].mode().iat[0])

    insights = [
        {
            "label": "二分类结论",
            "value": (
                f"共有 {attack_count}/{total_count} 条流量超过攻击阈值，"
                f"当前任务攻击占比为 {attack_rate}% 。"
            ),
        },
        {
            "label": "高危阈值",
            "value": f"攻击概率达到 {round(high_risk_threshold * 100, 1)}% 以上的流量被标记为高风险。",
        },
        {
            "label": "主导攻击行为",
            "value": f"当前结果的主导恶意行为类型为 {dominant_behavior}，家族/场景标签以 {dominant_family} 为主。",
        },
        {
            "label": "异常源定位",
            "value": f"最可疑的异常源标识为 {dominant_source_ip}，可结合结果明细继续追踪。",
        },
    ]
    return insights, warnings


def enrich_attack_analysis(
    df_raw: pd.DataFrame,
    feature_df: pd.DataFrame,
    result_df: pd.DataFrame,
    high_risk_threshold: float,
) -> tuple[pd.DataFrame, dict[str, object]]:
    result = result_df.copy()
    source_ip, source_ip_available, source_ip_column = resolve_source_ip(df_raw)
    existing_attack_type = resolve_existing_attack_type(df_raw)
    existing_family = resolve_existing_family(df_raw)
    existing_scenario = resolve_existing_scenario(df_raw)

    result["source_ip"] = source_ip
    result["risk_level"] = np.where(
        result["attack_probability"] >= high_risk_threshold,
        "高风险",
        np.where(result["is_attack"], "中风险", "正常"),
    )

    behavior_values: list[str] = []
    family_values: list[str] = []
    ctu_mapping_sources: list[str] = []
    attack_features = feature_df[result["is_attack"]].copy()
    predicted_behaviors, behavior_source = resolve_behavior_predictions(attack_features)

    for idx, record in result.iterrows():
        if not bool(record["is_attack"]):
            behavior_values.append("正常流量")
            family_values.append("Normal")
            ctu_mapping_sources.append("normal")
            continue

        text_behavior, text_family = map_text_behavior(existing_attack_type.loc[idx])
        if text_behavior is None:
            text_behavior, text_family = map_text_behavior(existing_family.loc[idx])

        ctu_behavior, ctu_family, ctu_source = resolve_ctu_behavior(
            scenario_value=existing_scenario.loc[idx],
            family_value=existing_family.loc[idx],
            attack_text=existing_attack_type.loc[idx],
        )
        if text_behavior is None and ctu_behavior is not None:
            text_behavior = ctu_behavior
        if text_family is None and ctu_family is not None:
            text_family = ctu_family

        if text_behavior is None:
            behavior = predicted_behaviors.loc[idx]
            ctu_mapping_sources.append(behavior_source)
        else:
            behavior = text_behavior
            ctu_mapping_sources.append(ctu_source or "keyword-mapping")

        family = existing_family.loc[idx] or text_family or "CTU-Unknown"
        behavior_values.append(behavior)
        family_values.append(family)

    result["behavior_type"] = behavior_values
    result["family_label"] = family_values
    result["behavior_source"] = ctu_mapping_sources
    result["prediction_label"] = np.where(result["is_attack"], "Botnet", "Normal")
    confidence_band_summary = build_confidence_band_summary(result)
    feature_gap_summary = build_feature_gap_summary(feature_df, result)
    analysis_highlights, analysis_warnings = build_analysis_highlights(result, high_risk_threshold)

    if not source_ip_available:
        analysis_warnings.append("原始流量缺少源 IP 字段，异常源定位已回退为 Flow 序号。")
    if behavior_source == "rule-fallback":
        analysis_warnings.append("攻击行为细分当前使用规则回退策略，建议优先补齐行为模型。")
    if int(result["attack_probability"].isna().sum()) > 0:
        analysis_warnings.append("攻击概率存在空值，系统已按默认流程补齐。")

    report = {
        "source_ip_available": source_ip_available,
        "source_ip_column": source_ip_column,
        "risk_levels": result["risk_level"].value_counts().to_dict(),
        "behavior_types": result["behavior_type"].value_counts().to_dict(),
        "behavior_inference_source": behavior_source,
        "behavior_model_available": behavior_model_available(),
        "behavior_model_name": get_behavior_model_name(),
        "ctu_behavior_source_breakdown": result["behavior_source"].value_counts().to_dict(),
        "confidence_band_summary": confidence_band_summary,
        "feature_gap_summary": feature_gap_summary,
        "decision_reason_summary": analysis_highlights,
        "analysis_warnings": analysis_warnings,
    }
    return result, report
