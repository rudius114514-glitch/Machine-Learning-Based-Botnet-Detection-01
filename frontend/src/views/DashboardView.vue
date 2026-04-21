<template>
  <div class="page">
    <div class="hero">
      <div>
        <div class="hero__eyebrow">Security Workbench</div>
        <h1>僵尸网络检测工作台</h1>
        <p>工作台只负责总览、引导和近期态势，检测、分析、评估、记录分别进入对应模块完成。</p>
      </div>
      <div class="hero__badge">
        {{ detectionStore.lastResult ? `最近任务：${detectionStore.lastResult.filename}` : "等待首次检测" }}
      </div>
    </div>

    <div class="metrics-grid">
      <div class="metric-card" v-for="item in metrics" :key="item.label">
        <div class="metric-card__label">{{ item.label }}</div>
        <div class="metric-card__value">{{ item.value }}</div>
        <div class="metric-card__hint">{{ item.hint }}</div>
      </div>
    </div>

    <div class="content-grid">
      <SectionPanel title="快捷入口" description="建议按 工作台 -> 流量检测 -> 威胁分析/实验评估 -> 任务记录 的顺序使用系统。">
        <div class="action-row">
          <el-button type="primary" @click="router.push('/detect')">开始检测</el-button>
          <el-button plain @click="router.push('/analysis')">威胁分析</el-button>
          <el-button plain @click="router.push('/evaluation')">实验评估</el-button>
          <el-button plain @click="router.push('/results')">任务记录</el-button>
        </div>
      </SectionPanel>

      <SectionPanel title="最近任务摘要" description="这里只保留最核心的任务回执，详细解读进入威胁分析和任务记录模块。">
        <div v-if="detectionStore.lastResult" class="tag-wall">
          <span class="tag">模型：{{ detailModelName }}</span>
          <span class="tag">特征：{{ detectionStore.lastResult.feature_scheme }}</span>
          <span class="tag">攻击占比：{{ detectionStore.lastResult.summary.attack_rate }}%</span>
          <span class="tag">高风险：{{ detectionStore.lastResult.summary.high_risk_count }}</span>
          <span class="tag">任务类型：{{ detectionStore.lastResult.task_type === "compare" ? "模型对比" : "单模型检测" }}</span>
        </div>
        <div v-else class="empty-state">尚未执行检测任务，先前往“流量检测”页面跑一次样例。</div>
      </SectionPanel>
    </div>

    <div class="content-grid">
      <SectionPanel title="近期风险趋势" description="用轻量趋势图观察最近任务的攻击占比变化，详细图表进入分析与记录模块查看。">
        <LineChart :points="historyTrendPoints" />
      </SectionPanel>

      <SectionPanel title="最近任务列表" description="从这里可快速跳到任务记录继续复盘，或前往威胁分析查看当前结果。">
        <div v-if="recentHistory.length" class="analysis-list">
          <div v-for="item in recentHistory" :key="item.task_id" class="analysis-item">
            <div class="analysis-item__title">{{ item.filename }}</div>
            <div class="analysis-item__text">
              {{ formatHistoryLine(item) }}
            </div>
          </div>
        </div>
        <div v-else class="empty-state">暂无历史任务记录。</div>
      </SectionPanel>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";

import LineChart from "../components/LineChart.vue";
import SectionPanel from "../components/SectionPanel.vue";
import { detectionStore, type HistoryItem } from "../stores/detectionStore";

const router = useRouter();

const recentHistory = computed(() => detectionStore.history.slice(0, 5));

const formatHistoryLabel = (createdAt: string | null | undefined, fallbackIndex: number) => {
  if (!createdAt) {
    return `任务${fallbackIndex + 1}`;
  }
  const date = new Date(createdAt);
  if (Number.isNaN(date.getTime())) {
    return `任务${fallbackIndex + 1}`;
  }
  return `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
};

const formatHistoryLine = (item: HistoryItem) => {
  const taskType = item.task_type === "compare" ? "模型对比" : "单模型检测";
  const time = item.created_at ? formatHistoryLabel(item.created_at, 0) : "--";
  return `${time} · ${taskType} · 攻击占比 ${item.attack_rate}%`;
};

const detailModelName = computed(() => {
  if (!detectionStore.lastResult) {
    return "--";
  }
  if (detectionStore.lastResult.task_type === "compare") {
    return `模型对比（${detectionStore.lastResult.compare_summary?.compared_models ?? 0}个）`;
  }
  return detectionStore.lastResult.model_name ?? "--";
});

const metrics = computed(() => [
  { label: "系统状态", value: "Ready", hint: "前后端统一工作流已打通" },
  {
    label: "最近攻击占比",
    value: detectionStore.lastResult ? `${detectionStore.lastResult.summary.attack_rate}%` : "--",
    hint: "来自最近一次检测任务",
  },
  {
    label: "历史任务数",
    value: String(detectionStore.history.length),
    hint: "任务记录模块可查看完整历史",
  },
  {
    label: "当前主流程",
    value: "工作台 -> 检测 -> 分析/评估 -> 记录",
    hint: "五个一级模块按真实使用路径组织",
  },
]);

const historyTrendPoints = computed(() =>
  recentHistory.value
    .slice()
    .reverse()
    .map((item, index) => ({
      label: formatHistoryLabel(item.created_at, index),
      value: item.attack_rate,
    })),
);
</script>
