from __future__ import annotations

from pathlib import Path

APP_TITLE = "Botnet Detector ML System"
APP_VERSION = "2.0.0"
APP_DESCRIPTION = (
    "A FastAPI backend for botnet binary detection, fine-grained malicious "
    "behavior analysis, and model comparison."
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODELS_DIR = PROJECT_ROOT / "models"
DATA_DIR = PROJECT_ROOT / "data"
MAPPINGS_DIR = DATA_DIR / "mappings"
SAMPLES_DIR = DATA_DIR / "samples"
RUNTIME_DIR = DATA_DIR / "runtime"
RESULT_STORE_PATH = RUNTIME_DIR / "results.json"
FEATURE_LAB_SNAPSHOT_PATH = RUNTIME_DIR / "feature_lab_snapshot.json"
FEATURE_LAB_SCHEME_STORE_PATH = RUNTIME_DIR / "feature_lab_schemes.json"

FULL_FEATURE_COLUMNS = [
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

TOP20_FEATURE_COLUMNS = [
    "SYN Flag Cnt",
    "Fwd Pkts/s",
    "Flow Pkts/s",
    "Bwd Pkts/s",
    "Init Bwd Win Byts",
    "Active Min",
    "Active Mean",
    "Fwd Pkt Len Min",
    "Bwd IAT Tot",
    "FIN Flag Cnt",
    "Bwd Pkt Len Std",
    "Active Max",
    "Pkt Size Avg",
    "Pkt Len Std",
    "Bwd IAT Max",
    "Flow IAT Mean",
    "Pkt Len Mean",
    "Bwd PSH Flags",
    "Bwd Pkt Len Max",
    "Flow Duration",
]

FEATURE_SCHEMES = {
    "top20": {
        "name": "Top20 关键特征",
        "description": "默认方案，基于相关性分析与特征重要性筛选后的 20 个关键特征。",
        "features": TOP20_FEATURE_COLUMNS,
    },
    "full57": {
        "name": "57维基线特征",
        "description": "保留 CICFlowMeter 原始 57 维流特征，用于基线实验对比。",
        "features": FULL_FEATURE_COLUMNS,
    },
}

MODEL_METRICS = {
    "logistic_regression": {
        "accuracy": 0.9269,
        "precision": 0.9323,
        "recall": 0.8914,
        "f1_score": 0.9114,
        "source": "BotNet_Detection.ipynb",
    },
    "logistic_regression_full57": {
        "accuracy": 0.9277,
        "precision": 0.9322,
        "recall": 0.8935,
        "f1_score": 0.9124,
        "source": "train_full57_models.py",
    },
    "random_forest": {
        "accuracy": 0.9974,
        "precision": 0.9967,
        "recall": 0.9972,
        "f1_score": 0.9969,
        "source": "BotNet_Detection.ipynb",
    },
    "random_forest_full57": {
        "accuracy": 0.9971,
        "precision": 0.9969,
        "recall": 0.9963,
        "f1_score": 0.9966,
        "source": "train_full57_models.py",
    },
    "xgboost": {
        "accuracy": 0.9979,
        "precision": 0.9980,
        "recall": 0.9971,
        "f1_score": 0.9976,
        "source": "BotNet_Detection.ipynb",
    },
    "lightgbm": {
        "accuracy": 0.9978,
        "precision": 0.9979,
        "recall": 0.9968,
        "f1_score": 0.9974,
        "source": "BotNet_Detection.ipynb",
    },
}

SAMPLE_DATASETS = {
    "ctu13_attack": {
        "name": "CTU13 攻击流量样例",
        "filename": "CTU13_Attack_Traffic_IP.csv",
        "description": "用于演示僵尸网络攻击流量检测、行为细分与源 IP 分析，附带合成 IP 元数据。",
        "expected_label": 1,
    },
    "ctu13_normal": {
        "name": "CTU13 正常流量样例",
        "filename": "CTU13_Normal_Traffic_IP.csv",
        "description": "用于演示正常流量检测、误报控制与正常源主机画像，附带合成 IP 元数据。",
        "expected_label": 0,
    },
    "ctu13_mixed_typical": {
        "name": "CTU13 混合典型流量样例",
        "filename": "CTU13_Mixed_Typical_Traffic_IP.csv",
        "description": "混合正常流量与多类典型攻击流量，用于联调真实检测、行为细分、模型对比与源 IP 分析。",
    },
}
