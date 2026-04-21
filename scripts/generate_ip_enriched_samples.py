from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import ipaddress

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "samples"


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


@dataclass(frozen=True)
class BehaviorProfile:
    behavior: str
    family: str
    scenario: str
    attack_type: str
    protocol: int
    dst_ports: tuple[int, ...]
    src_network: str
    dst_network: str
    src_base_port: int = 40000


BEHAVIOR_PROFILES: dict[str, BehaviorProfile] = {
    "C&C通信": BehaviorProfile(
        behavior="C&C通信",
        family="Sogou",
        scenario="CTU-07",
        attack_type="HTTP C2",
        protocol=6,
        dst_ports=(80, 443, 8080),
        src_network="10.20.7.0/24",
        dst_network="203.0.113.0/24",
        src_base_port=41000,
    ),
    "扫描探测": BehaviorProfile(
        behavior="扫描探测",
        family="Menti",
        scenario="CTU-06",
        attack_type="Port Scan",
        protocol=6,
        dst_ports=(21, 22, 23, 25, 80, 110, 135, 443, 445, 3389),
        src_network="10.20.6.0/24",
        dst_network="198.51.100.0/24",
        src_base_port=42000,
    ),
    "下载/传播": BehaviorProfile(
        behavior="下载/传播",
        family="Virut",
        scenario="CTU-13",
        attack_type="HTTP Download",
        protocol=6,
        dst_ports=(80, 443, 8080, 8443),
        src_network="10.20.13.0/24",
        dst_network="192.0.2.0/24",
        src_base_port=43000,
    ),
    "DDoS/拒绝服务": BehaviorProfile(
        behavior="DDoS/拒绝服务",
        family="Rbot",
        scenario="CTU-10",
        attack_type="DDoS Flood",
        protocol=17,
        dst_ports=(53, 80, 123, 443),
        src_network="10.20.10.0/24",
        dst_network="198.18.0.0/24",
        src_base_port=44000,
    ),
    "垃圾邮件/异常会话": BehaviorProfile(
        behavior="垃圾邮件/异常会话",
        family="Neris",
        scenario="CTU-09",
        attack_type="Spam Session",
        protocol=6,
        dst_ports=(25, 110, 143, 465, 587, 6667),
        src_network="10.20.9.0/24",
        dst_network="203.0.113.0/24",
        src_base_port=45000,
    ),
}

NORMAL_PROFILE = BehaviorProfile(
    behavior="正常流量",
    family="Normal",
    scenario="CTU-Normal",
    attack_type="Benign Flow",
    protocol=6,
    dst_ports=(53, 80, 123, 443, 8080),
    src_network="192.168.50.0/24",
    dst_network="203.0.113.0/24",
    src_base_port=46000,
)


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
    return feature_df.apply(lambda row: infer_behavior_from_row(row, thresholds), axis=1).astype(str)


def host_from_network(cidr: str, offset: int) -> str:
    network = ipaddress.ip_network(cidr)
    host_count = network.num_addresses - 2
    usable_offset = (offset % max(host_count, 1)) + 1
    return str(network.network_address + usable_offset)


def build_metadata_frame(df: pd.DataFrame, dataset_kind: str) -> pd.DataFrame:
    rng = np.random.default_rng(20260419 + len(df))
    feature_frame = df[FULL_FEATURE_COLUMNS].copy()
    labels = df["Label"].astype(int) if "Label" in df.columns else pd.Series([0] * len(df), index=df.index)
    behavior_labels = generate_pseudo_behavior_labels(feature_frame[labels == 1]) if int(labels.sum()) > 0 else pd.Series(dtype=str)
    start_time = datetime(2025, 4, 1, 8, 0, 0)

    rows: list[dict[str, object]] = []
    for row_pos, (_, row) in enumerate(df.iterrows()):
        is_attack = int(row.get("Label", 0)) == 1
        if is_attack:
            behavior = str(behavior_labels.loc[row.name])
            profile = BEHAVIOR_PROFILES[behavior]
            src_ip = host_from_network(profile.src_network, row_pos * 3 + int(rng.integers(1, 40)))
            dst_ip = host_from_network(profile.dst_network, row_pos * 5 + int(rng.integers(1, 80)))
            dst_port = int(profile.dst_ports[row_pos % len(profile.dst_ports)])
            src_port = int(profile.src_base_port + (row_pos % 1200))
        else:
            behavior = NORMAL_PROFILE.behavior
            profile = NORMAL_PROFILE
            src_ip = host_from_network(profile.src_network, row_pos * 2 + int(rng.integers(1, 50)))
            dst_ip = host_from_network(profile.dst_network, row_pos * 7 + int(rng.integers(1, 90)))
            dst_port = int(profile.dst_ports[row_pos % len(profile.dst_ports)])
            src_port = int(profile.src_base_port + (row_pos % 1500))

        protocol_name = "TCP" if profile.protocol == 6 else "UDP"
        timestamp = (start_time + timedelta(seconds=row_pos * 2 + int(rng.integers(0, 3)))).isoformat(sep=" ")
        flow_id = f"{src_ip}-{dst_ip}-{src_port}-{dst_port}-{protocol_name}-{dataset_kind}-{row_pos + 1}"
        rows.append(
            {
                "Flow ID": flow_id,
                "Src IP": src_ip,
                "Src Port": src_port,
                "Dst IP": dst_ip,
                "Dst Port": dst_port,
                "Protocol": profile.protocol,
                "Protocol Name": protocol_name,
                "Timestamp": timestamp,
                "Attack Type": profile.attack_type,
                "Family": profile.family,
                "Scenario": profile.scenario,
                "Synthetic IP Source": "generated-for-system-analysis",
            }
        )
    return pd.DataFrame(rows, index=df.index)


def enrich_dataset(input_name: str, output_name: str, dataset_kind: str) -> None:
    input_path = DATA_DIR / input_name
    output_path = DATA_DIR / output_name
    df = pd.read_csv(input_path, low_memory=False)
    metadata = build_metadata_frame(df, dataset_kind=dataset_kind)
    enriched = pd.concat([metadata, df], axis=1)
    enriched.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"saved: {output_path}")


def main() -> None:
    enrich_dataset("CTU13_Attack_Traffic.csv", "CTU13_Attack_Traffic_IP.csv", "attack")
    enrich_dataset("CTU13_Normal_Traffic.csv", "CTU13_Normal_Traffic_IP.csv", "normal")
    enrich_dataset("CTU13_Mixed_Typical_Traffic.csv", "CTU13_Mixed_Typical_Traffic_IP.csv", "mixed")


if __name__ == "__main__":
    main()
