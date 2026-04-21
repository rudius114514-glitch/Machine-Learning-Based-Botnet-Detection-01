from __future__ import annotations

from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
import streamlit as st

from detection_pipeline import FEATURE_COLUMNS, load_model, read_traffic_file, run_detection


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_ROOT / "models" / "best_botnet_model.pkl"
SAMPLE_NORMAL_PATH = PROJECT_ROOT / "data" / "samples" / "CTU13_Normal_Traffic.csv"
SAMPLE_ATTACK_PATH = PROJECT_ROOT / "data" / "samples" / "CTU13_Attack_Traffic.csv"


@st.cache_resource(show_spinner=False)
def get_model(path: Path):
    return load_model(path)


def _load_sample_traffic(sample_name: str) -> pd.DataFrame:
    if sample_name == "正常样例":
        return pd.read_csv(SAMPLE_NORMAL_PATH)
    if sample_name == "攻击样例":
        return pd.read_csv(SAMPLE_ATTACK_PATH)
    raise ValueError("Unknown sample selected.")


def _confidence_histogram(probability_series: pd.Series, bins: int = 10) -> pd.DataFrame:
    hist, edges = np.histogram(probability_series, bins=bins, range=(0.0, 1.0))
    labels = [f"{edges[i]:.1f} - {edges[i + 1]:.1f}" for i in range(len(edges) - 1)]
    return pd.DataFrame({"攻击置信度区间": labels, "样本数": hist})


def _render_title():
    st.set_page_config(
        page_title="Botnet Detector Streamlit",
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.title("🛡️ Botnet 流量智能检测系统")
    st.caption("Streamlit 前后端一体化版本：上传流量文件 -> 自动化特征提取 -> 模型推理 -> 结果与可视化展示")


def _render_sidebar():
    st.sidebar.header("系统配置")
    st.sidebar.write(f"模型路径: `{MODEL_PATH}`")
    threshold = st.sidebar.slider("异常判定阈值（攻击概率）", 0.00, 1.00, 0.50, 0.01)
    top_n = st.sidebar.slider("异常源IP TopN", 3, 20, 10, 1)
    return threshold, top_n


def _render_detection_summary(result_df: pd.DataFrame):
    total = len(result_df)
    attack_count = int(result_df["is_attack"].sum())
    normal_count = total - attack_count
    attack_rate = (attack_count / total * 100) if total else 0.0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("样本总量", f"{total}")
    col2.metric("异常流量", f"{attack_count}")
    col3.metric("正常流量", f"{normal_count}")
    col4.metric("异常占比", f"{attack_rate:.2f}%")


def _render_attack_table(result_df: pd.DataFrame, threshold: float):
    table_df = result_df.copy()
    table_df["高风险标记"] = np.where(
        table_df["attack_probability"] >= threshold,
        "高风险",
        "低风险",
    )
    table_df["置信度"] = (table_df["confidence"] * 100).round(2).astype(str) + "%"
    table_df["攻击概率"] = (table_df["attack_probability"] * 100).round(2).astype(str) + "%"

    attack_df = table_df[table_df["is_attack"]].sort_values(
        "attack_probability", ascending=False
    )
    st.subheader("异常流量明细")
    if attack_df.empty:
        st.success("当前样本中未检测到异常流量。")
        return

    st.dataframe(
        attack_df[
            [
                "sample_id",
                "source_ip",
                "prediction_label",
                "attack_type",
                "攻击概率",
                "置信度",
                "高风险标记",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )


def _render_charts(result_df: pd.DataFrame, feature_df: pd.DataFrame, top_n: int):
    st.subheader("统计可视化")
    left, right = st.columns(2)

    with left:
        st.markdown("**1) 流量分类分布**")
        category_count = (
            result_df["prediction_label"].value_counts().rename_axis("类别").reset_index(name="数量")
        )
        st.bar_chart(category_count.set_index("类别"))

        st.markdown("**2) 攻击置信度分布**")
        confidence_hist = _confidence_histogram(result_df["attack_probability"])
        st.bar_chart(confidence_hist.set_index("攻击置信度区间"))

    with right:
        st.markdown("**3) 异常源 IP TopN**")
        attack_only = result_df[result_df["is_attack"]]
        if attack_only.empty:
            st.info("无异常流量，暂无异常源 IP 统计。")
        else:
            ip_top = (
                attack_only["source_ip"]
                .value_counts()
                .head(top_n)
                .rename_axis("Source IP")
                .reset_index(name="异常次数")
            )
            st.bar_chart(ip_top.set_index("Source IP"))

        st.markdown("**4) 关键特征均值对比（正常 vs 异常）**")
        default_features = [
            "Flow Duration",
            "Flow Byts/s",
            "Flow Pkts/s",
            "Pkt Len Mean",
            "Pkt Len Std",
        ]
        available_defaults = [f for f in default_features if f in feature_df.columns]
        selectable_features = list(feature_df.columns)

        selected: List[str] = st.multiselect(
            "选择特征",
            options=selectable_features,
            default=available_defaults[:5] if available_defaults else selectable_features[:5],
        )
        if selected:
            combined = feature_df[selected].copy()
            combined["类别"] = result_df["prediction_label"].values
            mean_stats = combined.groupby("类别").mean(numeric_only=True).T
            st.line_chart(mean_stats)
        else:
            st.info("请选择至少一个特征以展示均值对比。")


def _render_extraction_report(report):
    with st.expander("自动化特征提取报告", expanded=False):
        st.write(f"提取策略: `{report['strategy']}`")
        st.write(f"匹配到标准特征数量: `{report['matched_standard_features']}` / 57")
        st.write(f"用于推理的特征数量: `{report['used_feature_count']}`")
        st.write(f"缺失值填充前总数: `{report['nan_before_fill']}`")
        st.write(f"缺失值填充后总数: `{report['nan_after_fill']}`")
        if report["missing_standard_features"]:
            st.warning(
                "检测到部分标准特征缺失，系统已启用兜底特征对齐策略。"
            )
            st.code(", ".join(report["missing_standard_features"]))
        if report["source_ip_available"]:
            st.success(f"已识别源 IP 字段: `{report['source_ip_column']}`")
        else:
            st.info("未识别到源 IP 列，系统使用 `Flow-序号` 作为来源标识。")


def main():
    _render_title()
    threshold, top_n = _render_sidebar()

    try:
        model = get_model(MODEL_PATH)
    except Exception as exc:  # noqa: BLE001
        st.error(f"模型加载失败: {exc}")
        st.stop()

    st.markdown("### 1) 上传流量文件")
    uploaded = st.file_uploader(
        "支持 CSV/TXT 格式。若你的文件包含源 IP 列，系统会自动提取并标记异常源地址。",
        type=["csv", "txt"],
        accept_multiple_files=False,
    )

    st.markdown("### 2) 或使用内置样例")
    sample_option = st.selectbox("选择样例数据", ["不使用样例", "正常样例", "攻击样例"])

    df_raw = None
    if uploaded is not None:
        try:
            df_raw = read_traffic_file(uploaded)
        except Exception as exc:  # noqa: BLE001
            st.error(f"上传文件解析失败: {exc}")
            st.stop()
    elif sample_option != "不使用样例":
        df_raw = _load_sample_traffic(sample_option)

    if df_raw is None:
        st.info("请上传流量文件或选择样例后开始检测。")
        st.stop()

    st.markdown("### 3) 数据预览")
    st.dataframe(df_raw.head(20), use_container_width=True)

    if st.button("开始检测", type="primary", use_container_width=True):
        try:
            result_df, feature_df, report = run_detection(df_raw, model)
        except Exception as exc:  # noqa: BLE001
            st.error(f"模型推理失败: {exc}")
            st.stop()

        st.markdown("### 4) 检测结果总览")
        _render_detection_summary(result_df)

        st.markdown("### 5) 异常标识与明细")
        _render_attack_table(result_df, threshold)

        st.markdown("### 6) 统计分布图表")
        _render_charts(result_df, feature_df, top_n)

        st.markdown("### 7) 自动化特征提取说明")
        _render_extraction_report(report)

        csv_bytes = result_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "下载检测结果 CSV",
            data=csv_bytes,
            file_name="botnet_detection_result.csv",
            mime="text/csv",
            use_container_width=True,
        )

    with st.expander("模型输入说明", expanded=False):
        st.write("当前模型使用 57 维特征作为输入，优先按标准字段名对齐：")
        st.code(", ".join(FEATURE_COLUMNS))


if __name__ == "__main__":
    main()
