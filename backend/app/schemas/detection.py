from __future__ import annotations

from typing import Optional, Union

from pydantic import BaseModel, Field


class ModelDescriptor(BaseModel):
    key: str
    name: str
    stage: str
    feature_scheme: str
    available: bool
    artifact_exists: bool
    dependencies_ready: bool
    description: str
    metrics: dict[str, Union[float, str]] = Field(default_factory=dict)


class FeatureScheme(BaseModel):
    key: str
    name: str
    description: str
    feature_count: int
    features: list[str]


class FeatureLabSchemeDescriptor(BaseModel):
    key: str
    name: str
    description: str
    task_type: str
    creation_mode: str
    feature_count: int
    features: list[str]
    system_defined: bool = False
    created_at: Optional[str] = None


class FeatureLabSchemeCreateRequest(BaseModel):
    scheme_name: str
    task_type: str
    creation_mode: str
    top_k: Optional[int] = None
    features: list[str] = Field(default_factory=list)
    description: str = ""


class SummaryCard(BaseModel):
    total: int
    attack_count: int
    normal_count: int
    attack_rate: float
    high_risk_count: int
    selected_model: str
    feature_scheme: str


class ChartSeries(BaseModel):
    name: str
    value: Union[int, float]


class DetectionResponse(BaseModel):
    task_id: str
    created_at: Optional[str] = None
    task_type: str = "single"
    input_mode: str = "upload"
    input_source_key: Optional[str] = None
    filename: str
    model_key: Optional[str] = None
    model_name: Optional[str] = None
    threshold: float
    high_risk_threshold: float
    feature_scheme: str
    features_used: list[str]
    summary: SummaryCard
    extraction_report: dict[str, object]
    behavior_summary: list[ChartSeries]
    family_summary: list[ChartSeries]
    risk_summary: list[ChartSeries]
    source_ip_topn: list[dict[str, object]]
    records: list[dict[str, object]]
    preview: list[dict[str, object]]
    compare_summary: Optional["CompareTaskSummary"] = None
    compare_results: list["CompareResultItem"] = Field(default_factory=list)


class CompareTaskRequest(BaseModel):
    input_mode: str
    sample_key: Optional[str] = None
    filename: Optional[str] = None
    model_keys: list[str]
    threshold: float
    high_risk_threshold: float
    feature_scheme: str
    top_n: int


class CompareTaskSummary(BaseModel):
    compared_models: int
    model_keys: list[str]
    model_names: list[str]
    min_attack_rate: float
    max_attack_rate: float
    attack_rate_gap: float


class CompareResultItem(BaseModel):
    task_id: str
    model_key: str
    model_name: str
    threshold: float
    high_risk_threshold: float
    feature_scheme: str
    features_used: list[str]
    summary: SummaryCard
    extraction_report: dict[str, object]
    behavior_summary: list[ChartSeries]
    family_summary: list[ChartSeries]
    risk_summary: list[ChartSeries]
    source_ip_topn: list[dict[str, object]]
    records: list[dict[str, object]]


class CompareTaskResponse(DetectionResponse):
    task_type: str = "compare"
    compare_summary: CompareTaskSummary
    compare_results: list[CompareResultItem]


class SampleDescriptor(BaseModel):
    key: str
    name: str
    filename: str
    description: str


class ResultHistoryItem(BaseModel):
    task_id: str
    created_at: Optional[str] = None
    task_type: str = "single"
    filename: str
    model_name: str
    feature_scheme: str
    attack_count: int
    total: int
    attack_rate: float
    model_count: int = 1


class StrategyModelRecommendation(BaseModel):
    model_key: str
    model_name: str
    feature_scheme: str
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    composite_score: float


class FeatureSchemeRecommendation(BaseModel):
    recommended_key: str
    recommended_name: str
    summary: str
    badge: str
    performance_gap: float
    top20_best_model: Optional[str] = None
    full57_best_model: Optional[str] = None


class StrategyRecommendationResponse(BaseModel):
    default_strategy: StrategyModelRecommendation
    best_offline_strategy: StrategyModelRecommendation
    feature_scheme_recommendation: FeatureSchemeRecommendation
    strategy_summary: str
    deployment_notes: list[str] = Field(default_factory=list)


DetectionResponse.model_rebuild()
CompareTaskResponse.model_rebuild()
