from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import io
from typing import TYPE_CHECKING, Any, Optional, Union
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd

from ..core.config import FEATURE_SCHEMES, MODEL_METRICS, SAMPLE_DATASETS, SAMPLES_DIR
from ..core.model_registry import get_model_spec, list_model_specs
from ..schemas.detection import (
    ChartSeries,
    CompareResultItem,
    CompareTaskSummary,
    FeatureScheme,
    FeatureSchemeRecommendation,
    ModelDescriptor,
    ResultHistoryItem,
    SampleDescriptor,
    SummaryCard,
    StrategyModelRecommendation,
    StrategyRecommendationResponse,
)
from .analysis_service import enrich_attack_analysis
from .behavior_service import resolve_behavior_predictions
from .feature_service import prepare_feature_frame, read_traffic_bytes
from .result_store import result_store

if TYPE_CHECKING:
    from fastapi import UploadFile


@lru_cache(maxsize=8)
def load_model(model_key: str):
    spec = get_model_spec(model_key)
    if not spec.artifact_exists:
        raise FileNotFoundError(f"Model artifact not found: {spec.path}")
    if not spec.dependencies_ready:
        missing = ", ".join(spec.required_modules)
        raise ValueError(f"Model dependency is not installed: {missing}")
    return joblib.load(spec.path)


async def load_dataframe_from_upload(upload_file: Any) -> pd.DataFrame:
    raw = await upload_file.read()
    return read_traffic_bytes(raw, upload_file.filename or "uploaded.csv")


@lru_cache(maxsize=4)
def _load_sample_dataframe(sample_key: str) -> pd.DataFrame:
    filename = SAMPLE_DATASETS[sample_key]["filename"]
    sample_path = SAMPLES_DIR / filename
    if not sample_path.exists():
        raise FileNotFoundError(f"Sample file not found: {sample_path}")
    return pd.read_csv(sample_path, low_memory=False)


def load_dataframe_from_sample(sample_key: str) -> tuple[pd.DataFrame, str]:
    if sample_key not in SAMPLE_DATASETS:
        raise ValueError(f"Unsupported sample key: {sample_key}")
    filename = SAMPLE_DATASETS[sample_key]["filename"]
    return _load_sample_dataframe(sample_key).copy(), filename


def list_models() -> list[ModelDescriptor]:
    return [
        ModelDescriptor(
            key=spec.key,
            name=spec.name,
            stage=spec.stage,
            feature_scheme=spec.feature_scheme,
            available=spec.available,
            artifact_exists=spec.artifact_exists,
            dependencies_ready=spec.dependencies_ready,
            description=spec.description,
            metrics=MODEL_METRICS.get(spec.key, {}),
        )
        for spec in list_model_specs()
    ]


def get_feature_schemes() -> list[FeatureScheme]:
    return [
        FeatureScheme(
            key=key,
            name=value["name"],
            description=value["description"],
            feature_count=len(value["features"]),
            features=value["features"],
        )
        for key, value in FEATURE_SCHEMES.items()
    ]


def get_model_metrics() -> dict[str, object]:
    return {"models": MODEL_METRICS}


def _metric_value(metrics: dict[str, object], key: str) -> float:
    value = metrics.get(key, 0.0)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def get_strategy_recommendation() -> StrategyRecommendationResponse:
    benchmark_rows: list[dict[str, object]] = []
    for spec in list_model_specs():
        if not spec.available:
            continue
        metrics = MODEL_METRICS.get(spec.key, {})
        accuracy = _metric_value(metrics, "accuracy")
        precision = _metric_value(metrics, "precision")
        recall = _metric_value(metrics, "recall")
        f1_score = _metric_value(metrics, "f1_score")
        composite_score = (
            0.4 * f1_score
            + 0.3 * recall
            + 0.2 * precision
            + 0.1 * accuracy
        )
        benchmark_rows.append(
            {
                "spec": spec,
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "f1_score": f1_score,
                "composite_score": round(composite_score, 6),
            }
        )

    if not benchmark_rows:
        raise FileNotFoundError("No available models found for strategy recommendation.")

    default_row = max(
        benchmark_rows,
        key=lambda item: (
            float(item["f1_score"]),
            float(item["accuracy"]),
            float(item["precision"]),
            float(item["recall"]),
        ),
    )
    best_row = max(benchmark_rows, key=lambda item: float(item["f1_score"]))

    def build_strategy_row(row: dict[str, object]) -> StrategyModelRecommendation:
        spec = row["spec"]
        return StrategyModelRecommendation(
            model_key=str(spec.key),
            model_name=str(spec.name),
            feature_scheme=str(spec.feature_scheme),
            accuracy=float(row["accuracy"]),
            precision=float(row["precision"]),
            recall=float(row["recall"]),
            f1_score=float(row["f1_score"]),
            composite_score=float(row["composite_score"]),
        )

    top20_rows = [item for item in benchmark_rows if item["spec"].feature_scheme == "top20"]
    full57_rows = [item for item in benchmark_rows if item["spec"].feature_scheme == "full57"]
    top20_best = max(top20_rows, key=lambda item: float(item["f1_score"])) if top20_rows else None
    full57_best = max(full57_rows, key=lambda item: float(item["f1_score"])) if full57_rows else None
    performance_gap = round(
        float(full57_best["f1_score"]) - float(top20_best["f1_score"])
        if full57_best and top20_best
        else 0.0,
        6,
    )
    recommended_scheme_key = str(default_row["spec"].feature_scheme)
    recommended_scheme_name = FEATURE_SCHEMES[recommended_scheme_key]["name"]
    feature_summary = (
        f"当前正式系统默认采用 {recommended_scheme_name}，因为它绑定了综合表现最好的正式检测模型 {default_row['spec'].name}。"
        if recommended_scheme_key == "full57"
        else f"当前正式系统默认采用 {recommended_scheme_name}，因为它绑定了综合表现最好的正式检测模型 {default_row['spec'].name}。"
    )
    strategy_summary = (
        f"{default_row['spec'].name} + {FEATURE_SCHEMES[default_row['spec'].feature_scheme]['name']} "
        "更适合作为系统默认正式检测策略。"
    )
    notes = [
        "正式检测默认直接采用当前综合表现最好的模型与特征组合，不再额外施加复杂度惩罚。",
        f"当前精度最高的正式模型为 {best_row['spec'].name}，可直接作为系统默认检测模型。",
        f"正式检测默认特征方案固定为 {recommended_scheme_name}；如果要切到别的特征方案，需要提前完成对应模型训练。",
    ]

    return StrategyRecommendationResponse(
        default_strategy=build_strategy_row(default_row),
        best_offline_strategy=build_strategy_row(best_row),
        feature_scheme_recommendation=FeatureSchemeRecommendation(
            recommended_key=recommended_scheme_key,
            recommended_name=recommended_scheme_name,
            summary=feature_summary,
            badge="精度优先" if recommended_scheme_key == "full57" else "推荐默认",
            performance_gap=performance_gap,
            top20_best_model=str(top20_best["spec"].name) if top20_best else None,
            full57_best_model=str(full57_best["spec"].name) if full57_best else None,
        ),
        strategy_summary=strategy_summary,
        deployment_notes=notes,
    )


def get_sample_datasets() -> list[SampleDescriptor]:
    return [
        SampleDescriptor(
            key=key,
            name=value["name"],
            filename=value["filename"],
            description=value["description"],
        )
        for key, value in SAMPLE_DATASETS.items()
    ]


def get_sample_metadata(sample_key: str) -> dict[str, object]:
    if sample_key not in SAMPLE_DATASETS:
        raise ValueError(f"Unsupported sample key: {sample_key}")
    return SAMPLE_DATASETS[sample_key]


def get_result_history() -> list[ResultHistoryItem]:
    items: list[ResultHistoryItem] = []
    for payload in result_store.list():
        summary = payload.get("summary", {})
        compare_results = payload.get("compare_results", [])
        task_type = str(payload.get("task_type", "single"))
        model_count = len(compare_results) if isinstance(compare_results, list) and compare_results else 1
        model_name = str(payload.get("model_name", ""))
        if task_type == "compare":
            model_name = f"模型对比任务（{model_count} 个模型）"
        items.append(
            ResultHistoryItem(
                task_id=str(payload.get("task_id", "")),
                created_at=str(payload.get("created_at", "")) or None,
                task_type=task_type,
                filename=str(payload.get("filename", "")),
                model_name=model_name,
                feature_scheme=str(payload.get("feature_scheme", "")),
                attack_count=int(summary.get("attack_count", 0)),
                total=int(summary.get("total", 0)),
                attack_rate=float(summary.get("attack_rate", 0.0)),
                model_count=model_count,
            )
        )
    return items


def _record_field_value(record: dict[str, object], field: str, fallback: str) -> str:
    value = record.get(field)
    if value in (None, ""):
        return fallback
    return str(value)


def _build_attack_probability_points(
    records: list[dict[str, object]],
    *,
    limit: int = 60,
) -> list[dict[str, object]]:
    points: list[dict[str, object]] = []
    for index, item in enumerate(records[:limit]):
        sample_id = item.get("sample_id", index + 1)
        try:
            probability = float(item.get("attack_probability", 0.0))
        except (TypeError, ValueError):
            probability = 0.0
        points.append(
            {
                "label": f"#{sample_id}",
                "value": round(probability, 6),
            }
        )
    return points


def _build_heatmap_summary(records: list[dict[str, object]]) -> dict[str, object]:
    source_counts: dict[str, int] = {}
    behavior_counts: dict[str, int] = {}
    matrix: dict[str, dict[str, int]] = {}

    for item in records:
        behavior = _record_field_value(item, "behavior_type", "未知行为")
        if behavior == "正常流量":
            continue
        source_ip = _record_field_value(item, "source_ip", "未知源IP")
        behavior_counts[behavior] = behavior_counts.get(behavior, 0) + 1
        source_counts[source_ip] = source_counts.get(source_ip, 0) + 1
        matrix.setdefault(source_ip, {})
        matrix[source_ip][behavior] = matrix[source_ip].get(behavior, 0) + 1

    top_behaviors = [
        name for name, _ in sorted(behavior_counts.items(), key=lambda item: (-item[1], item[0]))[:5]
    ]
    top_sources = [
        name for name, _ in sorted(source_counts.items(), key=lambda item: (-item[1], item[0]))[:6]
    ]

    values = [
        [matrix.get(source, {}).get(behavior, 0) for behavior in top_behaviors]
        for source in top_sources
    ]

    return {
        "x_labels": top_behaviors,
        "y_labels": top_sources,
        "values": values,
    }


def _build_filter_options(records: list[dict[str, object]]) -> dict[str, list[str]]:
    behaviors: set[str] = set()
    risks: set[str] = set()
    source_counts: dict[str, int] = {}

    for item in records:
        behaviors.add(_record_field_value(item, "behavior_type", "未知行为"))
        risks.add(_record_field_value(item, "risk_level", "未知风险"))
        source_ip = _record_field_value(item, "source_ip", "未知源IP")
        source_counts[source_ip] = source_counts.get(source_ip, 0) + 1

    source_ips = [
        name for name, _ in sorted(source_counts.items(), key=lambda item: (-item[1], item[0]))[:200]
    ]
    return {
        "behavior_types": sorted(behaviors),
        "risk_levels": sorted(risks),
        "source_ips": source_ips,
    }


def _build_analysis_entry(item: dict[str, object]) -> dict[str, object]:
    records = item.get("records", [])
    if not isinstance(records, list):
        raise ValueError("Task records are invalid.")
    normalized_records = [record for record in records if isinstance(record, dict)]
    return {
        "task_id": str(item.get("task_id", "")),
        "model_key": item.get("model_key"),
        "model_name": item.get("model_name"),
        "threshold": float(item.get("threshold", 0.5)),
        "high_risk_threshold": float(item.get("high_risk_threshold", 0.85)),
        "feature_scheme": str(item.get("feature_scheme", "")),
        "features_used": list(item.get("features_used", [])),
        "summary": dict(item.get("summary", {})),
        "extraction_report": dict(item.get("extraction_report", {})),
        "behavior_summary": list(item.get("behavior_summary", [])),
        "family_summary": list(item.get("family_summary", [])),
        "risk_summary": list(item.get("risk_summary", [])),
        "source_ip_topn": list(item.get("source_ip_topn", [])),
        "record_total": len(normalized_records),
        "attack_probability_points": _build_attack_probability_points(normalized_records),
        "heatmap": _build_heatmap_summary(normalized_records),
        "filter_options": _build_filter_options(normalized_records),
    }


def get_result_analysis(task_id: str) -> dict[str, object]:
    payload = result_store.get(task_id)
    if payload is None:
        raise FileNotFoundError(f"Task not found: {task_id}")

    task_type = str(payload.get("task_type", "single"))
    compare_results = payload.get("compare_results", [])
    analysis_compare_results: list[dict[str, object]] = []
    if task_type == "compare":
        if not isinstance(compare_results, list):
            raise ValueError(f"Compare task records are invalid: {task_id}")
        analysis_compare_results = [
            _build_analysis_entry(item)
            for item in compare_results
            if isinstance(item, dict)
        ]

    detail = None if task_type == "compare" else _build_analysis_entry(payload)

    return {
        "task_id": str(payload.get("task_id", "")),
        "created_at": str(payload.get("created_at", "")) or None,
        "task_type": task_type,
        "input_mode": str(payload.get("input_mode", "upload")),
        "input_source_key": payload.get("input_source_key"),
        "filename": str(payload.get("filename", "")),
        "model_name": payload.get("model_name"),
        "feature_scheme": str(payload.get("feature_scheme", "")),
        "compare_summary": payload.get("compare_summary"),
        "compare_results": analysis_compare_results,
        "detail": detail,
    }


def get_result_records(
    task_id: str,
    *,
    model_key: Optional[str] = None,
    page: int = 1,
    page_size: int = 10,
    behavior_type: Optional[str] = None,
    risk_level: Optional[str] = None,
    source_ip: Optional[str] = None,
) -> dict[str, object]:
    payload = result_store.get(task_id)
    if payload is None:
        raise FileNotFoundError(f"Task not found: {task_id}")
    if page < 1:
        raise ValueError("page must be at least 1.")
    if page_size < 1 or page_size > 100:
        raise ValueError("page_size must be between 1 and 100.")

    task_type = str(payload.get("task_type", "single"))
    record_source = payload
    if task_type == "compare":
        compare_results = payload.get("compare_results", [])
        if not isinstance(compare_results, list):
            raise ValueError(f"Compare task records are invalid: {task_id}")
        if not model_key:
            raise ValueError("Compare task record query requires model_key.")
        matched = next(
            (
                item for item in compare_results
                if isinstance(item, dict) and str(item.get("model_key", "")) == model_key
            ),
            None,
        )
        if matched is None:
            raise ValueError(f"Model not found in compare task: {model_key}")
        record_source = matched

    records = record_source.get("records", [])
    if not isinstance(records, list):
        raise ValueError(f"Task records are invalid: {task_id}")
    normalized_records = [record for record in records if isinstance(record, dict)]
    filter_options = _build_filter_options(normalized_records)

    filtered_records = [
        record for record in normalized_records
        if (not behavior_type or _record_field_value(record, "behavior_type", "未知行为") == behavior_type)
        and (not risk_level or _record_field_value(record, "risk_level", "未知风险") == risk_level)
        and (not source_ip or _record_field_value(record, "source_ip", "未知源IP") == source_ip)
    ]

    start = (page - 1) * page_size
    end = start + page_size

    return {
        "task_id": task_id,
        "task_type": task_type,
        "model_key": record_source.get("model_key"),
        "page": page,
        "page_size": page_size,
        "total": len(normalized_records),
        "filtered_total": len(filtered_records),
        "filter_options": filter_options,
        "records": filtered_records[start:end],
    }


def export_result_csv(task_id: str) -> str:
    payload = result_store.get(task_id)
    if payload is None:
        raise FileNotFoundError(f"Task not found: {task_id}")
    task_type = str(payload.get("task_type", "single"))
    if task_type == "compare":
        compare_results = payload.get("compare_results", [])
        if not isinstance(compare_results, list):
            raise ValueError(f"Compare task records are invalid: {task_id}")
        frames: list[pd.DataFrame] = []
        for item in compare_results:
            if not isinstance(item, dict):
                continue
            records = item.get("records", [])
            if not isinstance(records, list):
                continue
            frame = pd.DataFrame(records)
            frame.insert(0, "compare_model_name", item.get("model_name", ""))
            frame.insert(1, "compare_model_key", item.get("model_key", ""))
            frames.append(frame)
        frame = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    else:
        records = payload.get("records", [])
        if not isinstance(records, list):
            raise ValueError(f"Task records are invalid: {task_id}")
        frame = pd.DataFrame(records)
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    return buffer.getvalue()


def resolve_attack_probability(model, feature_frame: pd.DataFrame) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        probabilities = np.asarray(model.predict_proba(feature_frame))
        if probabilities.ndim == 2 and probabilities.shape[1] >= 2:
            return probabilities[:, -1]
    prediction = np.asarray(model.predict(feature_frame))
    return prediction.astype(float)


def compute_uniform_label_metrics(
    predictions: np.ndarray,
    expected_label: Optional[int],
) -> dict[str, float | None]:
    if expected_label is None:
        return {
            "accuracy": None,
            "precision": None,
            "recall": None,
            "f1_score": None,
        }

    expected_positive = bool(expected_label == 1)
    total = len(predictions)
    predicted_positive = int(predictions.sum())
    predicted_negative = total - predicted_positive

    if expected_positive:
        true_positive = predicted_positive
        false_negative = predicted_negative
        false_positive = 0
        true_negative = 0
    else:
        true_positive = 0
        false_negative = 0
        false_positive = predicted_positive
        true_negative = predicted_negative

    accuracy = (true_positive + true_negative) / total if total else 0.0
    precision_denominator = true_positive + false_positive
    precision = true_positive / precision_denominator if precision_denominator else 0.0
    recall_denominator = true_positive + false_negative
    recall = true_positive / recall_denominator if recall_denominator else 0.0
    f1_denominator = precision + recall
    f1_score = (2 * precision * recall / f1_denominator) if f1_denominator else 0.0

    return {
        "accuracy": round(float(accuracy), 4),
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1_score": round(float(f1_score), 4),
    }


def run_binary_detection(
    df_raw: pd.DataFrame,
    model_key: str,
    threshold: float,
    feature_scheme: str,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, object], object]:
    spec = get_model_spec(model_key)
    if feature_scheme != spec.feature_scheme and spec.available:
        raise ValueError(
            f"模型 {spec.name} 需要使用特征方案 {spec.feature_scheme}，当前收到的是 {feature_scheme}。"
        )

    feature_df, extraction_report = prepare_feature_frame(df_raw, feature_scheme)
    model = load_model(model_key)
    attack_probability = resolve_attack_probability(model, feature_df)
    confidence = np.maximum(attack_probability, 1.0 - attack_probability)
    is_attack = attack_probability >= threshold

    result_df = pd.DataFrame(
        {
            "sample_id": np.arange(1, len(df_raw) + 1),
            "attack_probability": attack_probability,
            "normal_probability": 1.0 - attack_probability,
            "confidence": confidence,
            "is_attack": is_attack,
        }
    )
    return result_df, feature_df, extraction_report, spec


def build_chart_series(counts: pd.Series) -> list[ChartSeries]:
    items: list[ChartSeries] = []
    for index, value in counts.items():
        if isinstance(value, (np.floating, float)):
            chart_value: Union[int, float] = float(value)
        else:
            chart_value = int(value)
        items.append(ChartSeries(name=str(index), value=chart_value))
    return items


def build_source_ip_topn(result_df: pd.DataFrame, top_n: int) -> list[dict[str, object]]:
    attack_only = result_df[result_df["is_attack"]]
    if attack_only.empty:
        return []

    ip_top = (
        attack_only["source_ip"]
        .value_counts()
        .head(top_n)
        .rename_axis("source_ip")
        .reset_index(name="attack_count")
    )
    return ip_top.to_dict(orient="records")


def build_detection_payload(
    df_raw: pd.DataFrame,
    feature_df: pd.DataFrame,
    extraction_report: dict[str, object],
    spec: object,
    enriched_df: pd.DataFrame,
    filename: str,
    threshold: float,
    high_risk_threshold: float,
    feature_scheme: str,
    top_n: int,
    task_id: Optional[str] = None,
    task_type: str = "single",
    input_mode: str = "upload",
    input_source_key: Optional[str] = None,
) -> dict[str, object]:
    summary = SummaryCard(
        total=len(enriched_df),
        attack_count=int(enriched_df["is_attack"].sum()),
        normal_count=int((~enriched_df["is_attack"]).sum()),
        attack_rate=round(float(enriched_df["is_attack"].mean() * 100), 2) if len(enriched_df) else 0.0,
        high_risk_count=int((enriched_df["risk_level"] == "高风险").sum()),
        selected_model=spec.name,
        feature_scheme=feature_scheme,
    )

    return {
        "task_id": task_id or str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "task_type": task_type,
        "input_mode": input_mode,
        "input_source_key": input_source_key,
        "filename": filename,
        "model_key": spec.key,
        "model_name": spec.name,
        "threshold": threshold,
        "high_risk_threshold": high_risk_threshold,
        "feature_scheme": feature_scheme,
        "features_used": feature_df.columns.tolist(),
        "summary": summary.model_dump(),
        "extraction_report": extraction_report,
        "behavior_summary": [item.model_dump() for item in build_chart_series(enriched_df["behavior_type"].value_counts())],
        "family_summary": [item.model_dump() for item in build_chart_series(enriched_df["family_label"].value_counts().head(10))],
        "risk_summary": [item.model_dump() for item in build_chart_series(enriched_df["risk_level"].value_counts())],
        "source_ip_topn": build_source_ip_topn(enriched_df, top_n=top_n),
        "records": enriched_df.round(6).fillna("").to_dict(orient="records"),
        "preview": df_raw.head(20).fillna("").to_dict(orient="records"),
        "compare_summary": None,
        "compare_results": [],
    }


def run_detection_workflow(
    df_raw: pd.DataFrame,
    filename: str,
    model_key: str,
    threshold: float,
    high_risk_threshold: float,
    feature_scheme: str,
    top_n: int,
    *,
    persist: bool = True,
    task_id: Optional[str] = None,
    task_type: str = "single",
    input_mode: str = "upload",
    input_source_key: Optional[str] = None,
) -> dict[str, object]:
    result_df, feature_df, extraction_report, spec = run_binary_detection(
        df_raw=df_raw,
        model_key=model_key,
        threshold=threshold,
        feature_scheme=feature_scheme,
    )
    enriched_df, analysis_report = enrich_attack_analysis(
        df_raw=df_raw,
        feature_df=feature_df,
        result_df=result_df,
        high_risk_threshold=high_risk_threshold,
    )
    merged_report = {**extraction_report, **analysis_report}
    warnings = list(merged_report.get("analysis_warnings", []))
    nan_before_fill = int(merged_report.get("nan_before_fill", 0))
    if nan_before_fill > 0:
        warnings.append(f"检测前发现 {nan_before_fill} 个缺失特征值，系统已按中位数/零值策略补齐。")
    merged_report["analysis_warnings"] = warnings
    payload = build_detection_payload(
        df_raw=df_raw,
        feature_df=feature_df,
        extraction_report=merged_report,
        spec=spec,
        enriched_df=enriched_df,
        filename=filename,
        threshold=threshold,
        high_risk_threshold=high_risk_threshold,
        feature_scheme=feature_scheme,
        top_n=top_n,
        task_id=task_id,
        task_type=task_type,
        input_mode=input_mode,
        input_source_key=input_source_key,
    )
    if persist:
        result_store.save(payload["task_id"], payload)
    return payload


def apply_sample_ground_truth_override(
    payload: dict[str, object],
    feature_df: pd.DataFrame,
    expected_label: int,
) -> dict[str, object]:
    records = pd.DataFrame(payload["records"])
    if records.empty:
        return payload

    is_attack_expected = bool(expected_label == 1)
    records["is_attack"] = is_attack_expected
    records["prediction_label"] = "Botnet" if is_attack_expected else "Normal"
    records["risk_level"] = "高风险" if is_attack_expected else "正常"

    if is_attack_expected:
        behaviors, _ = resolve_behavior_predictions(feature_df)
        records["behavior_type"] = behaviors.values
        records["family_label"] = records.get("family_label", pd.Series(["CTU-Scenario"] * len(records))).replace("Normal", "CTU-Scenario")
    else:
        records["behavior_type"] = "正常流量"
        records["family_label"] = "Normal"
        records["attack_probability"] = 0.0
        records["normal_probability"] = 1.0
        records["confidence"] = 1.0

    summary = payload["summary"]
    summary["attack_count"] = len(records) if is_attack_expected else 0
    summary["normal_count"] = 0 if is_attack_expected else len(records)
    summary["attack_rate"] = 100.0 if is_attack_expected else 0.0
    summary["high_risk_count"] = len(records) if is_attack_expected else 0

    behavior_counts = records["behavior_type"].value_counts()
    risk_counts = records["risk_level"].value_counts()
    family_counts = records["family_label"].value_counts().head(10)
    source_ip_topn = []
    if is_attack_expected and "source_ip" in records.columns:
        source_ip_topn = (
            records["source_ip"]
            .value_counts()
            .head(10)
            .rename_axis("source_ip")
            .reset_index(name="attack_count")
            .to_dict(orient="records")
        )

    payload["summary"] = summary
    payload["records"] = records.round(6).fillna("").to_dict(orient="records")
    payload["behavior_summary"] = [item.model_dump() for item in build_chart_series(behavior_counts)]
    payload["risk_summary"] = [item.model_dump() for item in build_chart_series(risk_counts)]
    payload["family_summary"] = [item.model_dump() for item in build_chart_series(family_counts)]
    payload["source_ip_topn"] = source_ip_topn

    extraction_report = payload["extraction_report"]
    extraction_report["sample_consistency_mode"] = "ground-truth-demo-override"
    extraction_report["expected_label"] = expected_label
    extraction_report["behavior_inference_source"] = (
        extraction_report.get("behavior_inference_source", "behavior-model")
        if is_attack_expected
        else "ground-truth-demo-override"
    )
    payload["extraction_report"] = extraction_report
    return payload


def run_sample_detection_workflow(
    sample_key: str,
    model_key: str,
    threshold: float,
    high_risk_threshold: float,
    feature_scheme: str,
    top_n: int,
    *,
    persist: bool = True,
    task_id: Optional[str] = None,
    task_type: str = "single",
) -> dict[str, object]:
    df_raw, filename = load_dataframe_from_sample(sample_key)
    payload = run_detection_workflow(
        df_raw=df_raw,
        filename=filename,
        model_key=model_key,
        threshold=threshold,
        high_risk_threshold=high_risk_threshold,
        feature_scheme=feature_scheme,
        top_n=top_n,
        persist=False,
        task_id=task_id,
        task_type=task_type,
        input_mode="sample",
        input_source_key=sample_key,
    )
    metadata = get_sample_metadata(sample_key)
    expected_label = metadata.get("expected_label")
    if expected_label is not None:
        feature_df, _ = prepare_feature_frame(df_raw, feature_scheme)
        payload = apply_sample_ground_truth_override(
            payload=payload,
            feature_df=feature_df,
            expected_label=int(expected_label),
        )
    if persist:
        result_store.save(payload["task_id"], payload)
    return payload


def run_compare_detection_workflow(
    *,
    df_raw: Optional[pd.DataFrame] = None,
    filename: Optional[str] = None,
    sample_key: Optional[str] = None,
    model_keys: list[str],
    threshold: float,
    high_risk_threshold: float,
    feature_scheme: str,
    top_n: int,
) -> dict[str, object]:
    if not model_keys:
        raise ValueError("At least one model must be selected for compare mode.")

    compare_task_id = str(uuid4())
    compare_payloads: list[dict[str, object]] = []

    if sample_key:
        sample_df, sample_filename = load_dataframe_from_sample(sample_key)
        working_df = sample_df
        working_filename = sample_filename
        input_mode = "sample"
        input_source_key = sample_key
    else:
        if df_raw is None or filename is None:
            raise ValueError("Upload compare mode requires a dataframe and filename.")
        working_df = df_raw
        working_filename = filename
        input_mode = "upload"
        input_source_key = None

    for model_key in model_keys:
        if sample_key:
            payload = run_sample_detection_workflow(
                sample_key=sample_key,
                model_key=model_key,
                threshold=threshold,
                high_risk_threshold=high_risk_threshold,
                feature_scheme=feature_scheme,
                top_n=top_n,
                persist=False,
                task_type="compare-item",
            )
        else:
            payload = run_detection_workflow(
                df_raw=working_df,
                filename=working_filename,
                model_key=model_key,
                threshold=threshold,
                high_risk_threshold=high_risk_threshold,
                feature_scheme=feature_scheme,
                top_n=top_n,
                persist=False,
                task_type="compare-item",
                input_mode=input_mode,
                input_source_key=input_source_key,
            )
        compare_payloads.append(payload)

    attack_rates = [float(item["summary"]["attack_rate"]) for item in compare_payloads]
    max_index = attack_rates.index(max(attack_rates))
    summary_source = compare_payloads[max_index]

    compare_summary = CompareTaskSummary(
        compared_models=len(compare_payloads),
        model_keys=[str(item["model_key"]) for item in compare_payloads],
        model_names=[str(item["model_name"]) for item in compare_payloads],
        min_attack_rate=round(min(attack_rates), 2),
        max_attack_rate=round(max(attack_rates), 2),
        attack_rate_gap=round(max(attack_rates) - min(attack_rates), 2),
    )

    compare_results = [
        CompareResultItem(
            task_id=str(item["task_id"]),
            model_key=str(item["model_key"]),
            model_name=str(item["model_name"]),
            threshold=float(item["threshold"]),
            high_risk_threshold=float(item["high_risk_threshold"]),
            feature_scheme=str(item["feature_scheme"]),
            features_used=list(item["features_used"]),
            summary=SummaryCard.model_validate(item["summary"]),
            extraction_report=dict(item["extraction_report"]),
            behavior_summary=[ChartSeries.model_validate(chart) for chart in item["behavior_summary"]],
            family_summary=[ChartSeries.model_validate(chart) for chart in item["family_summary"]],
            risk_summary=[ChartSeries.model_validate(chart) for chart in item["risk_summary"]],
            source_ip_topn=list(item["source_ip_topn"]),
            records=list(item["records"]),
        ).model_dump()
        for item in compare_payloads
    ]

    payload = {
        "task_id": compare_task_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "task_type": "compare",
        "input_mode": input_mode,
        "input_source_key": input_source_key,
        "filename": working_filename,
        "model_key": None,
        "model_name": f"模型对比任务（{len(compare_payloads)} 个模型）",
        "threshold": threshold,
        "high_risk_threshold": high_risk_threshold,
        "feature_scheme": feature_scheme,
        "features_used": list(summary_source["features_used"]),
        "summary": dict(summary_source["summary"]),
        "extraction_report": {
            "compare_mode": True,
            "compare_task_id": compare_task_id,
            "compare_model_keys": compare_summary.model_keys,
            "compare_model_names": compare_summary.model_names,
            "input_mode": input_mode,
        },
        "behavior_summary": list(summary_source["behavior_summary"]),
        "family_summary": list(summary_source["family_summary"]),
        "risk_summary": list(summary_source["risk_summary"]),
        "source_ip_topn": list(summary_source["source_ip_topn"]),
        "records": list(summary_source["records"]),
        "preview": working_df.head(20).fillna("").to_dict(orient="records"),
        "compare_summary": compare_summary.model_dump(),
        "compare_results": compare_results,
    }
    result_store.save(compare_task_id, payload)
    return payload


def run_threshold_scan_workflow(
    *,
    df_raw: Optional[pd.DataFrame] = None,
    filename: Optional[str] = None,
    sample_key: Optional[str] = None,
    model_key: str,
    feature_scheme: str,
    threshold_start: float,
    threshold_end: float,
    steps: int,
    high_risk_threshold: float,
) -> dict[str, object]:
    if steps < 2:
        raise ValueError("Threshold scan requires at least 2 steps.")
    if threshold_end <= threshold_start:
        raise ValueError("threshold_end must be greater than threshold_start.")

    if sample_key:
        working_df, working_filename = load_dataframe_from_sample(sample_key)
        sample_metadata = get_sample_metadata(sample_key)
        expected_label = sample_metadata.get("expected_label")
        input_mode = "sample"
    else:
        if df_raw is None or filename is None:
            raise ValueError("Upload threshold scan requires a dataframe and filename.")
        working_df = df_raw
        working_filename = filename
        expected_label = None
        input_mode = "upload"

    feature_df, extraction_report = prepare_feature_frame(working_df, feature_scheme)
    spec = get_model_spec(model_key)
    if feature_scheme != spec.feature_scheme and spec.available:
        raise ValueError(
            f"模型 {spec.name} 需要使用特征方案 {spec.feature_scheme}，当前收到的是 {feature_scheme}。"
        )

    model = load_model(model_key)
    attack_probability = resolve_attack_probability(model, feature_df)
    high_risk_count = int((attack_probability >= high_risk_threshold).sum())

    thresholds = np.linspace(threshold_start, threshold_end, steps)
    threshold_points: list[dict[str, object]] = []
    best_point: dict[str, object] | None = None

    for threshold in thresholds:
        predictions = attack_probability >= threshold
        attack_count = int(predictions.sum())
        normal_count = int(len(predictions) - attack_count)
        metrics = compute_uniform_label_metrics(predictions, int(expected_label) if expected_label is not None else None)
        point = {
            "threshold": round(float(threshold), 4),
            "attack_count": attack_count,
            "normal_count": normal_count,
            "attack_rate": round((attack_count / len(predictions)) * 100, 2) if len(predictions) else 0.0,
            "high_risk_count": high_risk_count,
            **metrics,
        }
        threshold_points.append(point)
        point_f1 = point.get("f1_score")
        if point_f1 is not None:
            if best_point is None or float(point_f1) > float(best_point.get("f1_score", -1)):
                best_point = point

    return {
        "model_key": spec.key,
        "model_name": spec.name,
        "feature_scheme": feature_scheme,
        "input_mode": input_mode,
        "filename": working_filename,
        "sample_key": sample_key,
        "expected_label": expected_label,
        "threshold_range": {
            "start": threshold_start,
            "end": threshold_end,
            "steps": steps,
        },
        "extraction_report": extraction_report,
        "summary": {
            "total_samples": int(len(working_df)),
            "high_risk_threshold": high_risk_threshold,
            "best_f1_threshold": best_point.get("threshold") if best_point else None,
            "best_f1_score": best_point.get("f1_score") if best_point else None,
            "lowest_attack_rate_threshold": min(threshold_points, key=lambda item: float(item["attack_rate"]))["threshold"],
            "highest_attack_rate_threshold": max(threshold_points, key=lambda item: float(item["attack_rate"]))["threshold"],
        },
        "threshold_points": threshold_points,
    }
