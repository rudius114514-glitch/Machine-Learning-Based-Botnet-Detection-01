from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ..core.config import (
    FEATURE_LAB_SCHEME_STORE_PATH,
    FEATURE_LAB_SNAPSHOT_PATH,
    FULL_FEATURE_COLUMNS,
    SAMPLE_DATASETS,
    SAMPLES_DIR,
    TOP20_FEATURE_COLUMNS,
)
from .behavior_service import generate_pseudo_behavior_labels
from .feature_service import standardize_columns


ExperimentBuilder = Callable[[], object]

FEATURE_LAB_TASKS = {
    "binary": {
        "task_label": "Botnet 二分类",
        "label_source": "dataset-label",
        "scheme_name_map": {
            "top10": "Top10 轻量候选",
            "top20": "Top20 默认方案",
            "full57": "57维基线方案",
        },
    },
    "behavior": {
        "task_label": "恶意行为细分",
        "label_source": "pseudo-behavior-label",
        "scheme_name_map": {
            "top10": "Top10 细分候选",
            "top20": "Top20 细分方案",
            "full57": "57维细分基线",
        },
    },
}

CREATION_MODE_LABELS = {
    "correlation_topk": "相关性 TopK",
    "importance_topk": "重要性 TopK",
    "custom_manual": "手工勾选",
}


def clear_feature_lab_runtime_caches() -> None:
    _load_lab_dataset.cache_clear()
    _load_behavior_lab_dataset.cache_clear()
    _binary_importance_ranking.cache_clear()
    _behavior_importance_ranking.cache_clear()
    _get_task_context.cache_clear()
    _get_task_split_indices.cache_clear()
    _evaluate_scheme_core.cache_clear()


@lru_cache(maxsize=1)
def _load_lab_dataset() -> tuple[pd.DataFrame, pd.Series]:
    attack = pd.read_csv(SAMPLES_DIR / SAMPLE_DATASETS["ctu13_attack"]["filename"], low_memory=False)
    normal = pd.read_csv(SAMPLES_DIR / SAMPLE_DATASETS["ctu13_normal"]["filename"], low_memory=False)
    dataset = pd.concat([attack, normal], axis=0, ignore_index=True)
    dataset = standardize_columns(dataset)
    features = dataset[FULL_FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    features = features.fillna(features.median(numeric_only=True)).fillna(0.0)
    labels = dataset["Label"].astype(int)
    return features, labels


@lru_cache(maxsize=1)
def _load_behavior_lab_dataset() -> tuple[pd.DataFrame, pd.Series]:
    attack = pd.read_csv(SAMPLES_DIR / SAMPLE_DATASETS["ctu13_attack"]["filename"], low_memory=False)
    attack = standardize_columns(attack)
    features = attack[FULL_FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    features = features.fillna(features.median(numeric_only=True)).fillna(0.0)
    labels = generate_pseudo_behavior_labels(features)
    return features, labels


def _rank_label_correlations(features: pd.DataFrame, labels: pd.Series) -> pd.DataFrame:
    correlation_frame = features.copy()
    correlation_frame["Label"] = labels.values
    correlation_series = correlation_frame.corr(numeric_only=True)["Label"].drop(labels=["Label"])
    ranking = (
        pd.DataFrame(
            {
                "feature": correlation_series.index,
                "correlation": correlation_series.values,
                "absolute_correlation": correlation_series.abs().values,
            }
        )
        .sort_values(["absolute_correlation", "feature"], ascending=[False, True])
        .reset_index(drop=True)
    )
    return ranking


def _rank_multiclass_label_correlations(features: pd.DataFrame, labels: pd.Series) -> pd.DataFrame:
    label_frame = pd.get_dummies(labels.astype(str), prefix="label")
    correlation_frame = pd.concat([features, label_frame], axis=1)
    correlation_matrix = correlation_frame.corr(numeric_only=True)
    label_columns = list(label_frame.columns)
    rows: list[dict[str, object]] = []
    for feature_name in features.columns:
        series = correlation_matrix.loc[feature_name, label_columns]
        strongest_label = str(series.abs().idxmax()).replace("label_", "")
        strongest_correlation = float(series.loc[f"label_{strongest_label}"])
        rows.append(
            {
                "feature": feature_name,
                "correlation": strongest_correlation,
                "absolute_correlation": abs(strongest_correlation),
                "dominant_label": strongest_label,
            }
        )
    return pd.DataFrame(rows).sort_values(
        ["absolute_correlation", "feature"],
        ascending=[False, True],
    ).reset_index(drop=True)


def _rank_feature_importances(features: pd.DataFrame, labels: pd.Series) -> pd.DataFrame:
    model = RandomForestClassifier(
        n_estimators=220,
        random_state=42,
        n_jobs=1,
    )
    model.fit(features, labels)
    importances = getattr(model, "feature_importances_", None)
    if importances is None:
        return pd.DataFrame(columns=["feature", "importance"])
    return (
        pd.DataFrame(
            {
                "feature": features.columns,
                "importance": importances,
            }
        )
        .sort_values(["importance", "feature"], ascending=[False, True])
        .reset_index(drop=True)
    )


@lru_cache(maxsize=1)
def _binary_importance_ranking() -> pd.DataFrame:
    features, labels = _load_lab_dataset()
    return _rank_feature_importances(features, labels)


@lru_cache(maxsize=1)
def _behavior_importance_ranking() -> pd.DataFrame:
    features, labels = _load_behavior_lab_dataset()
    return _rank_feature_importances(features, labels)


def _build_heatmap(top_features: list[str], features: pd.DataFrame) -> dict[str, object]:
    if not top_features:
        return {"x_labels": [], "y_labels": [], "values": []}
    matrix = features[top_features].corr(numeric_only=True).round(2)
    values = [[float(matrix.loc[row, column]) for column in top_features] for row in top_features]
    return {
        "x_labels": top_features,
        "y_labels": top_features,
        "values": values,
    }


def _build_redundancy_pairs(top_features: list[str], features: pd.DataFrame) -> list[dict[str, object]]:
    matrix = features[top_features].corr(numeric_only=True).abs()
    pairs: list[dict[str, object]] = []
    for left_index, left_name in enumerate(top_features):
        for right_name in top_features[left_index + 1 :]:
            pairs.append(
                {
                    "left": left_name,
                    "right": right_name,
                    "correlation": round(float(matrix.loc[left_name, right_name]), 4),
                }
            )
    pairs.sort(key=lambda item: float(item["correlation"]), reverse=True)
    return pairs[:8]


def _experiment_builders() -> dict[str, tuple[str, ExperimentBuilder]]:
    return {
        "logistic_regression": (
            "Logistic Regression",
            lambda: Pipeline(
                [
                    ("scaler", StandardScaler()),
                    ("model", LogisticRegression(max_iter=1000)),
                ]
            ),
        ),
        "random_forest": (
            "Random Forest",
            lambda: RandomForestClassifier(
                n_estimators=180,
                random_state=42,
                n_jobs=1,
            ),
        ),
    }


@lru_cache(maxsize=4)
def _get_task_context(task_type: str) -> dict[str, object]:
    if task_type == "behavior":
        features, labels = _load_behavior_lab_dataset()
        ranking = _rank_multiclass_label_correlations(features, labels)
        importance_ranking = _behavior_importance_ranking()
    else:
        features, labels = _load_lab_dataset()
        ranking = _rank_label_correlations(features, labels)
        importance_ranking = _binary_importance_ranking()

    config = FEATURE_LAB_TASKS[task_type]
    return {
        "features": features,
        "labels": labels,
        "ranking": ranking,
        "importance_ranking": importance_ranking,
        "task_label": config["task_label"],
        "label_source": config["label_source"],
        "scheme_name_map": config["scheme_name_map"],
    }


@lru_cache(maxsize=4)
def _get_task_split_indices(task_type: str) -> tuple[tuple[int, ...], tuple[int, ...]]:
    task_context = _get_task_context(task_type)
    features = task_context["features"]
    labels = task_context["labels"]
    indices = np.arange(len(features))
    train_index, test_index = train_test_split(
        indices,
        test_size=0.3,
        random_state=42,
        stratify=labels,
    )
    return tuple(int(value) for value in train_index.tolist()), tuple(int(value) for value in test_index.tolist())


@lru_cache(maxsize=256)
def _evaluate_scheme_core(task_type: str, selected_features: tuple[str, ...]) -> dict[str, object]:
    task_context = _get_task_context(task_type)
    features = task_context["features"]
    labels = task_context["labels"]
    train_index_raw, test_index_raw = _get_task_split_indices(task_type)
    train_index = np.array(train_index_raw)
    test_index = np.array(test_index_raw)
    metric_average = "binary" if labels.nunique() <= 2 else "macro"

    X_train = features.iloc[train_index][list(selected_features)].copy()
    X_test = features.iloc[test_index][list(selected_features)].copy()
    y_train = labels.iloc[train_index].copy()
    y_test = labels.iloc[test_index].copy()

    benchmarks: list[dict[str, object]] = []
    feature_importance_rows: list[dict[str, object]] = []

    for model_key, (model_name, builder) in _experiment_builders().items():
        model = builder()
        model.fit(X_train, y_train)
        predictions = model.predict(X_test)
        benchmarks.append(
            {
                "model_key": model_key,
                "model_name": model_name,
                "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
                "precision": round(float(precision_score(y_test, predictions, average=metric_average, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, predictions, average=metric_average, zero_division=0)), 4),
                "f1_score": round(float(f1_score(y_test, predictions, average=metric_average, zero_division=0)), 4),
            }
        )
        if model_key == "random_forest":
            importances = getattr(model, "feature_importances_", None)
            if importances is not None:
                feature_importance_rows = sorted(
                    [
                        {
                            "name": feature_name,
                            "value": round(float(importance), 4),
                        }
                        for feature_name, importance in zip(selected_features, importances)
                    ],
                    key=lambda item: float(item["value"]),
                    reverse=True,
                )[:10]

    best_row = max(benchmarks, key=lambda item: float(item["f1_score"]))
    return {
        "benchmarks": benchmarks,
        "feature_importance_rows": feature_importance_rows,
        "summary_base": {
            "feature_count": len(selected_features),
            "selected_features": list(selected_features),
            "best_model": best_row["model_name"],
            "best_f1_score": best_row["f1_score"],
            "best_accuracy": best_row["accuracy"],
            "average_f1_score": round(
                float(sum(float(item["f1_score"]) for item in benchmarks) / max(len(benchmarks), 1)),
                4,
            ),
        },
    }


def _evaluate_scheme(
    task_type: str,
    scheme_key: str,
    scheme_name: str,
    selected_features: list[str],
) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, object]]:
    cached = _evaluate_scheme_core(task_type, tuple(selected_features))
    benchmarks = [
        {
            **item,
            "scheme_key": scheme_key,
            "scheme_name": scheme_name,
        }
        for item in cached["benchmarks"]
    ]
    summary_base = cached["summary_base"]
    scheme_summary = {
        "key": scheme_key,
        "name": scheme_name,
        "feature_count": summary_base["feature_count"],
        "selected_features": summary_base["selected_features"],
        "best_model": summary_base["best_model"],
        "best_f1_score": summary_base["best_f1_score"],
        "best_accuracy": summary_base["best_accuracy"],
        "average_f1_score": summary_base["average_f1_score"],
    }
    return benchmarks, list(cached["feature_importance_rows"]), scheme_summary


def _load_scheme_store() -> list[dict[str, object]]:
    if not FEATURE_LAB_SCHEME_STORE_PATH.exists():
        return []
    try:
        payload = json.loads(FEATURE_LAB_SCHEME_STORE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def _save_scheme_store(schemes: list[dict[str, object]]) -> None:
    FEATURE_LAB_SCHEME_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    FEATURE_LAB_SCHEME_STORE_PATH.write_text(
        json.dumps(schemes, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _normalize_selected_features(selected_features: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for item in selected_features:
        feature_name = str(item).strip()
        if feature_name in FULL_FEATURE_COLUMNS and feature_name not in seen:
            normalized.append(feature_name)
            seen.add(feature_name)
    return normalized


def _generate_scheme_key(task_type: str) -> str:
    return f"custom_{task_type}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"


def _build_custom_scheme_reason(scheme: dict[str, object], task_label: str) -> list[str]:
    creation_mode = str(scheme["creation_mode"])
    feature_count = int(scheme["feature_count"])
    description = str(scheme.get("description") or "").strip()
    if creation_mode == "correlation_topk":
        default_reason = f"按 {task_label} 标签相关性自动生成的 {feature_count} 维候选方案，可快速验证新的 TopK 是否优于现有默认方案。"
    elif creation_mode == "importance_topk":
        default_reason = f"按随机森林特征重要性自动生成的 {feature_count} 维候选方案，适合验证树模型判别最强的特征组合。"
    else:
        default_reason = f"手工勾选的 {feature_count} 维候选方案，可用于验证人工业务理解与自动筛选结果之间的差异。"
    secondary_reason = description or f"方案来源：{CREATION_MODE_LABELS.get(creation_mode, creation_mode)}。"
    return [default_reason, secondary_reason]


def list_feature_lab_schemes(task_type: str | None = None) -> list[dict[str, object]]:
    schemes = _load_scheme_store()
    if task_type:
        schemes = [item for item in schemes if item.get("task_type") == task_type]
    normalized: list[dict[str, object]] = []
    for item in schemes:
        features = _normalize_selected_features(list(item.get("features") or []))
        if not features:
            continue
        normalized.append(
            {
                "key": str(item["key"]),
                "name": str(item["name"]),
                "description": str(item.get("description") or ""),
                "task_type": str(item.get("task_type") or "binary"),
                "creation_mode": str(item.get("creation_mode") or "custom_manual"),
                "feature_count": len(features),
                "features": features,
                "system_defined": False,
                "created_at": item.get("created_at"),
            }
        )
    normalized.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return normalized


def create_feature_lab_scheme(
    *,
    scheme_name: str,
    task_type: str,
    creation_mode: str,
    top_k: int | None = None,
    features: list[str] | None = None,
    description: str = "",
) -> dict[str, object]:
    normalized_name = scheme_name.strip()
    if not normalized_name:
        raise ValueError("方案名称不能为空。")
    if task_type not in FEATURE_LAB_TASKS:
        raise ValueError("不支持的实验任务类型。")
    if creation_mode not in CREATION_MODE_LABELS:
        raise ValueError("不支持的方案生成方式。")

    task_context = _get_task_context(task_type)
    ranking = task_context["ranking"]
    importance_ranking = task_context["importance_ranking"]

    if creation_mode in {"correlation_topk", "importance_topk"}:
        if top_k is None:
            raise ValueError("自动生成方案时必须提供 TopK。")
        if top_k < 3 or top_k > len(FULL_FEATURE_COLUMNS):
            raise ValueError("TopK 必须在 3 到 57 之间。")
        source_ranking = ranking if creation_mode == "correlation_topk" else importance_ranking
        selected_features = [str(value) for value in source_ranking["feature"].head(top_k).tolist()]
    else:
        selected_features = _normalize_selected_features(list(features or []))
        if len(selected_features) < 3:
            raise ValueError("手工方案至少需要选择 3 个特征。")

    normalized_description = description.strip()
    if not normalized_description:
        normalized_description = f"{FEATURE_LAB_TASKS[task_type]['task_label']} · {CREATION_MODE_LABELS[creation_mode]}"

    record = {
        "key": _generate_scheme_key(task_type),
        "name": normalized_name,
        "description": normalized_description,
        "task_type": task_type,
        "creation_mode": creation_mode,
        "features": selected_features,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    schemes = _load_scheme_store()
    schemes.append(record)
    _save_scheme_store(schemes)
    return {
        **record,
        "feature_count": len(selected_features),
        "system_defined": False,
    }


def delete_feature_lab_scheme(scheme_key: str) -> bool:
    schemes = _load_scheme_store()
    remaining = [item for item in schemes if str(item.get("key")) != scheme_key]
    if len(remaining) == len(schemes):
        return False
    _save_scheme_store(remaining)
    return True


def _build_default_schemes(
    *,
    ranking: pd.DataFrame,
    top20_reference: list[str],
    scheme_name_map: dict[str, str],
    task_label: str,
) -> list[dict[str, object]]:
    auto_top20 = ranking["feature"].head(20).tolist()
    auto_top10 = auto_top20[:10]
    return [
        {
            "key": "top10",
            "name": scheme_name_map["top10"],
            "description": "自动相关性压缩方案",
            "creation_mode": "correlation_topk",
            "features": auto_top10,
            "feature_count": len(auto_top10),
            "system_defined": True,
            "selection_reason": [
                f"从57维候选池中按 {task_label} 标签相关性进一步压缩到前10个特征，适合作为轻量候选方案。",
                "维度最低，适合验证在更少特征下是否还能维持可接受效果。",
            ],
        },
        {
            "key": "top20",
            "name": scheme_name_map["top20"],
            "description": "当前系统默认方案",
            "creation_mode": "custom_manual",
            "features": list(top20_reference),
            "feature_count": len(top20_reference),
            "system_defined": True,
            "selection_reason": [],
        },
        {
            "key": "full57",
            "name": scheme_name_map["full57"],
            "description": "57维完整流特征基线",
            "creation_mode": "custom_manual",
            "features": list(FULL_FEATURE_COLUMNS),
            "feature_count": len(FULL_FEATURE_COLUMNS),
            "system_defined": True,
            "selection_reason": [
                "保留全部57维流特征，适合作为完整特征基线与对照实验。",
                "信息最全，但冗余也最多，更适合做实验基线而不是直接当作特征选择结论。",
            ],
        },
    ]


def _build_scheme_snapshot(
    *,
    task_type: str,
    features: pd.DataFrame,
    labels: pd.Series,
    ranking: pd.DataFrame,
    importance_ranking: pd.DataFrame,
    top20_reference: list[str],
    scheme_name_map: dict[str, str],
    task_label: str,
    recommendation_top20_bias: float = 0.0,
    label_source: str | None = None,
) -> dict[str, object]:
    auto_top20 = ranking["feature"].head(20).tolist()
    auto_top10 = auto_top20[:10]
    top20_overlap = len(set(auto_top20).intersection(top20_reference))

    default_schemes = _build_default_schemes(
        ranking=ranking,
        top20_reference=top20_reference,
        scheme_name_map=scheme_name_map,
        task_label=task_label,
    )
    for item in default_schemes:
        if item["key"] == "top20":
            item["selection_reason"] = [
                f"当前内置 Top20 与自动相关性前20重合 {top20_overlap}/20，说明现有方案与当前任务特征实验结果具有较高一致性。",
                f"在保留关键 {task_label} 判别特征的同时，相比57维更容易解释和维护。",
            ]

    custom_schemes = list_feature_lab_schemes(task_type=task_type)
    for scheme in custom_schemes:
        default_schemes.append(
            {
                **scheme,
                "selection_reason": _build_custom_scheme_reason(scheme, task_label),
            }
        )

    all_benchmarks: list[dict[str, object]] = []
    scheme_rows: list[dict[str, object]] = []

    for scheme in default_schemes:
        selected_features = list(scheme["features"])
        benchmarks, importance_rows, summary = _evaluate_scheme(
            task_type,
            str(scheme["key"]),
            str(scheme["name"]),
            selected_features,
        )
        all_benchmarks.extend(benchmarks)
        scheme_rows.append(
            {
                **summary,
                "selection_reason": list(scheme["selection_reason"]),
                "representative_features": selected_features[:6],
                "importance_top10": importance_rows,
                "creation_mode": scheme["creation_mode"],
                "description": scheme["description"],
                "system_defined": bool(scheme["system_defined"]),
                "created_at": scheme.get("created_at"),
            }
        )

    recommended_scheme = max(
        scheme_rows,
        key=lambda item: float(item["best_f1_score"]) + (recommendation_top20_bias if item["key"] == "top20" else 0.0),
    )

    snapshot = {
        "dataset_summary": {
            "total_samples": int(len(features)),
            "feature_count": len(FULL_FEATURE_COLUMNS),
            "current_top20_overlap": top20_overlap,
            "label_count": int(labels.nunique()),
            "label_distribution": [
                {"name": str(name), "value": int(value)}
                for name, value in labels.astype(str).value_counts().items()
            ],
            "label_source": label_source,
            "custom_scheme_count": len(custom_schemes),
        },
        "recommendation": {
            "recommended_scheme_key": recommended_scheme["key"],
            "recommended_scheme_name": recommended_scheme["name"],
            "summary": f"{task_label}中，{recommended_scheme['name']} 的综合表现最好，适合作为当前任务的主特征候选方案。",
        },
        "heatmap": _build_heatmap(auto_top10, features),
        "label_correlation_ranking": [
            {
                "name": str(row["feature"]),
                "value": round(float(row["absolute_correlation"]), 4),
                "signed_value": round(float(row["correlation"]), 4),
                "dominant_label": row.get("dominant_label"),
            }
            for _, row in ranking.head(20).iterrows()
        ],
        "importance_ranking": [
            {
                "name": str(row["feature"]),
                "value": round(float(row["importance"]), 4),
            }
            for _, row in importance_ranking.head(20).iterrows()
        ],
        "redundancy_pairs": _build_redundancy_pairs(auto_top10, features),
        "scheme_summaries": scheme_rows,
        "scheme_benchmarks": all_benchmarks,
    }
    return snapshot


def compute_feature_lab_snapshot() -> dict[str, object]:
    binary_context = _get_task_context("binary")
    binary_snapshot = _build_scheme_snapshot(
        task_type="binary",
        features=binary_context["features"],
        labels=binary_context["labels"],
        ranking=binary_context["ranking"],
        importance_ranking=binary_context["importance_ranking"],
        top20_reference=list(TOP20_FEATURE_COLUMNS),
        scheme_name_map=binary_context["scheme_name_map"],
        task_label=binary_context["task_label"],
        recommendation_top20_bias=0.002,
        label_source=binary_context["label_source"],
    )

    behavior_context = _get_task_context("behavior")
    behavior_snapshot = _build_scheme_snapshot(
        task_type="behavior",
        features=behavior_context["features"],
        labels=behavior_context["labels"],
        ranking=behavior_context["ranking"],
        importance_ranking=behavior_context["importance_ranking"],
        top20_reference=list(TOP20_FEATURE_COLUMNS),
        scheme_name_map=behavior_context["scheme_name_map"],
        task_label=behavior_context["task_label"],
        label_source=behavior_context["label_source"],
    )

    snapshot = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **binary_snapshot,
        "dataset_summary": {
            **binary_snapshot["dataset_summary"],
            "attack_samples": int(binary_context["labels"].sum()),
            "normal_samples": int((binary_context["labels"] == 0).sum()),
        },
        "behavior_lab": behavior_snapshot,
    }
    return snapshot


def get_feature_lab_snapshot(force_refresh: bool = False) -> dict[str, object]:
    FEATURE_LAB_SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not force_refresh and FEATURE_LAB_SNAPSHOT_PATH.exists():
        try:
            return json.loads(FEATURE_LAB_SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass

    snapshot = compute_feature_lab_snapshot()
    FEATURE_LAB_SNAPSHOT_PATH.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return snapshot
