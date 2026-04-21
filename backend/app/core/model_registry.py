from __future__ import annotations

from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from .config import MODELS_DIR


@dataclass(frozen=True)
class ModelSpec:
    key: str
    name: str
    path: Path
    feature_scheme: str
    description: str
    stage: str
    required_modules: tuple[str, ...] = ()

    @property
    def artifact_exists(self) -> bool:
        return self.path.exists()

    @property
    def dependencies_ready(self) -> bool:
        return all(find_spec(module_name) is not None for module_name in self.required_modules)

    @property
    def available(self) -> bool:
        return self.artifact_exists and self.dependencies_ready


MODEL_SPECS = [
    ModelSpec(
        key="logistic_regression",
        name="Logistic Regression",
        path=MODELS_DIR / "botnet_lr_top20.pkl",
        feature_scheme="top20",
        description="轻量级线性分类模型，适合作为系统基线对比。",
        stage="binary",
    ),
    ModelSpec(
        key="logistic_regression_full57",
        name="Logistic Regression (57维)",
        path=MODELS_DIR / "botnet_lr_full57.pkl",
        feature_scheme="full57",
        description="基于57维完整流特征训练的线性分类模型。",
        stage="binary",
    ),
    ModelSpec(
        key="random_forest",
        name="Random Forest",
        path=MODELS_DIR / "botnet_rf_top20.pkl",
        feature_scheme="top20",
        description="基于集成树模型的二分类检测器，兼顾精度和稳定性。",
        stage="binary",
    ),
    ModelSpec(
        key="random_forest_full57",
        name="Random Forest (57维)",
        path=MODELS_DIR / "botnet_rf_full57.pkl",
        feature_scheme="full57",
        description="基于57维完整流特征训练的随机森林检测器。",
        stage="binary",
    ),
    ModelSpec(
        key="xgboost",
        name="XGBoost",
        path=MODELS_DIR / "best_botnet_model.pkl",
        feature_scheme="full57",
        description="当前 notebook 中表现最优的增强树模型。",
        stage="binary",
        required_modules=("xgboost",),
    ),
    ModelSpec(
        key="lightgbm",
        name="LightGBM",
        path=MODELS_DIR / "botnet_lgbm_top20.pkl",
        feature_scheme="top20",
        description="高效梯度提升树模型，用于高维流特征对比实验。",
        stage="binary",
        required_modules=("lightgbm",),
    ),
]


def get_model_spec(model_key: str) -> ModelSpec:
    for spec in MODEL_SPECS:
        if spec.key == model_key:
            return spec
    raise ValueError(f"Unsupported model key: {model_key}")


def list_model_specs() -> list[ModelSpec]:
    return MODEL_SPECS.copy()
