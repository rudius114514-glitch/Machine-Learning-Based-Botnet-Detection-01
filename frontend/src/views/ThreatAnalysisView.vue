<template>
  <div class="page">
    <div class="page-header">
      <h2>威胁分析</h2>
      <p>围绕当前任务做深入研判，重点查看整体态势、异常流量结构、关联追踪和样本明细。</p>
    </div>

    <div v-if="analysisLoading" class="empty-state">正在加载当前任务的分析摘要，请稍候...</div>

    <SectionPanel title="当前任务与切换" description="把当前任务信息、历史任务切换和模型对照选择合并到一个紧凑板块。">
      <div v-if="currentTask && detailResult" class="analysis-control-board">
        <div class="analysis-control-board__summary">
          <div class="tag-wall">
            <span class="tag">任务ID：{{ currentTask.task_id }}</span>
            <span class="tag">文件：{{ currentTask.filename }}</span>
            <span class="tag">任务类型：{{ taskTypeLabel }}</span>
            <span class="tag">当前模型：{{ detailResult.model_name ?? "未知模型" }}</span>
            <span class="tag">特征方案：{{ detailResult.feature_scheme }}</span>
            <span class="tag">时间：{{ formattedCurrentTaskTime }}</span>
          </div>
        </div>

        <div class="analysis-control-board__actions">
          <div class="analysis-control-board__field">
            <div class="analysis-control-board__label">切换任务</div>
            <el-select
              :model-value="currentTask.task_id"
              filterable
              placeholder="选择历史任务"
              @change="handleTaskSelection"
            >
              <el-option
                v-for="item in recentHistory"
                :key="item.task_id"
                :label="`${item.filename} · ${formatDateTime(item.created_at)}`"
                :value="item.task_id"
              />
            </el-select>
          </div>

          <div v-if="compareModelOptions.length" class="analysis-control-board__field">
            <div class="analysis-control-board__label">主视图模型</div>
            <el-select v-model="activeCompareModelKey" placeholder="选择主视图模型">
              <el-option v-for="item in compareModelOptions" :key="item.model_key" :label="item.model_name" :value="item.model_key" />
            </el-select>
          </div>

          <div v-if="compareReferenceOptions.length" class="analysis-control-board__field">
            <div class="analysis-control-board__label">对照模型</div>
            <el-select v-model="compareReferenceModelKey" placeholder="选择对照模型">
              <el-option v-for="item in compareReferenceOptions" :key="item.model_key" :label="item.model_name" :value="item.model_key" />
            </el-select>
          </div>

          <div class="analysis-control-board__buttons">
            <el-button plain @click="router.push('/results')">查看任务记录</el-button>
          </div>
        </div>
      </div>
      <div v-else class="empty-state">当前没有可分析的任务，请先在流量检测中生成一条正式检测任务。</div>
    </SectionPanel>

    <div v-if="currentTask && detailResult" class="analysis-tabs">
      <el-tabs v-model="activeSection" stretch>
        <el-tab-pane label="整体态势" name="overview">
          <div class="result-stack">
            <TaskReportHeader
              :title="reportTitle"
              :summary="reportSummary"
              :conclusion="reportConclusion"
              :tone="reportTone"
            />

            <ConclusionCards :cards="reportCards" />

            <div class="content-grid">
              <SectionPanel title="整体结构" description="从攻击占比、主行为类型和风险等级快速判断任务态势。">
                <div class="content-grid report-grid--compact">
                  <PieChart :data="attackNormalPie" center-label="流量" />
                  <PieChart :data="riskPie" center-label="风险" />
                </div>
              </SectionPanel>

              <SectionPanel title="判定依据与系统提示" description="把二分类结论、行为细分依据和系统告警集中解释。">
                <InsightList :items="decisionReasonSummary" :warnings="analysisWarnings" />
              </SectionPanel>
            </div>

            <div class="content-grid">
              <SectionPanel title="主行为类型" description="先看最主要的恶意行为类型。">
                <SimpleBarChart :data="detailResult.behavior_summary.slice(0, 6)" />
              </SectionPanel>

              <SectionPanel title="判定稳定度" description="这里反映的是模型对当前判定结果的稳定程度，不等于攻击意图百分比。">
                <PieChart :data="confidenceBandPie" center-label="稳定度" />
                <div class="inline-help">高稳定度表示模型对“攻击”或“正常”的判断更确定，不代表整批流量 100% 都是攻击。</div>
              </SectionPanel>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="异常流量分析" name="anomaly">
          <div class="result-stack">
            <div class="content-grid">
              <SectionPanel title="行为类型分布" description="恶意流量主要集中在哪些攻击行为。">
                <SimpleBarChart :data="detailResult.behavior_summary" />
              </SectionPanel>

              <SectionPanel title="家族/场景分布" description="保留 CTU 家族与场景细分结果。">
                <SimpleBarChart :data="detailResult.family_summary" />
              </SectionPanel>
            </div>

            <div class="content-grid">
              <SectionPanel
                v-if="currentTask.task_type === 'compare'"
                title="模型左右对照"
                description="把主视图模型和对照模型并排展示，直接比较攻击占比、高风险、行为结构和离线指标。"
              >
                <div class="compare-overview-strip">
                  <div class="compare-overview-strip__item">
                    <span>攻击占比差</span>
                    <strong>{{ compareAttackGapLabel }}</strong>
                  </div>
                  <div class="compare-overview-strip__item">
                    <span>高风险差值</span>
                    <strong>{{ compareHighRiskGapLabel }}</strong>
                  </div>
                  <div class="compare-overview-strip__item">
                    <span>F1 差值</span>
                    <strong>{{ compareF1GapLabel }}</strong>
                  </div>
                </div>

                <div class="compare-matrix">
                  <div class="compare-matrix__header">主视图模型</div>
                  <div class="compare-matrix__header">差值</div>
                  <div class="compare-matrix__header">对照模型</div>
                  <template v-for="row in compareMetricRows" :key="row.label">
                    <div class="compare-matrix__value">
                      <span class="compare-matrix__metric">{{ row.label }}</span>
                      <strong>{{ row.left }}</strong>
                    </div>
                    <div class="compare-matrix__delta" :class="row.deltaTone">{{ row.delta }}</div>
                    <div class="compare-matrix__value compare-matrix__value--right">
                      <span class="compare-matrix__metric">{{ row.label }}</span>
                      <strong>{{ row.right }}</strong>
                    </div>
                  </template>
                </div>

                <div class="compare-dual-grid">
                  <div v-for="item in comparePanels" :key="item.key" class="compare-model-card">
                    <div class="compare-model-card__header">
                      <div>
                        <div class="compare-model-card__eyebrow">{{ item.role }}</div>
                        <div class="compare-model-card__title">{{ item.modelName }}</div>
                        <div class="compare-model-card__description">{{ item.description }}</div>
                      </div>
                      <div class="compare-model-card__badge">{{ item.summary.attack_rate }}%</div>
                    </div>

                    <div class="compare-model-card__metrics">
                      <div v-for="metric in item.metrics" :key="metric.label" class="compare-model-card__metric">
                        <span>{{ metric.label }}</span>
                        <strong>{{ metric.value }}</strong>
                      </div>
                    </div>

                    <div class="compare-model-card__charts">
                      <div>
                        <div class="compare-model-card__chart-title">主行为类型</div>
                        <SimpleBarChart :data="item.behaviorData" />
                      </div>
                      <div>
                        <div class="compare-model-card__chart-title">家族/场景</div>
                        <SimpleBarChart :data="item.familyData" />
                      </div>
                    </div>
                  </div>
                </div>
              </SectionPanel>

              <SectionPanel
                v-else
                title="关键特征差异"
                description="展示攻击流量与正常流量的特征均值差异，帮助解释异常来源。"
              >
                <div v-if="featureGapCategories.length" class="result-stack">
                  <GroupedBarChart :categories="featureGapCategories" :series="featureGapSeries" />
                  <div class="inline-help">
                    特征差异越大，说明它在当前任务里越有助于区分攻击与正常流量。
                  </div>
                </div>
                <div v-else class="empty-state">当前任务无法构建攻击/正常特征差异，通常是因为整批样本标签一致。</div>
              </SectionPanel>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="关联追踪" name="trace">
          <div class="result-stack">
            <div class="content-grid">
              <SectionPanel title="异常源 IP TopN" description="辅助定位最可疑的攻击来源。">
                <SimpleBarChart :data="sourceIpChart" />
              </SectionPanel>

              <SectionPanel title="攻击概率走势" description="观察整批样本的攻击概率波动。">
                <LineChart :points="attackProbabilityPoints" color="#d25565" />
              </SectionPanel>
            </div>

            <SectionPanel title="源 IP × 行为类型热力图" description="查看哪些源 IP 对应哪些恶意行为。">
              <HeatmapChart :x-labels="heatmapXLabels" :y-labels="heatmapYLabels" :values="heatmapValues" />
            </SectionPanel>
          </div>
        </el-tab-pane>

        <el-tab-pane label="样本明细" name="details">
          <div class="result-stack">
            <div class="tag-wall">
              <span class="tag">当前模型：{{ detailResult.model_name ?? "未知模型" }}</span>
              <span class="tag">总样本：{{ detailResult.record_total }}</span>
              <span class="tag">筛选后：{{ recordsState?.filtered_total ?? 0 }}</span>
              <span class="tag">当前页：{{ detailCurrentPage }}</span>
              <span class="tag">每页条数：{{ detailPageSize }}</span>
            </div>

            <div class="content-grid">
              <el-select v-model="selectedBehaviorType" clearable filterable placeholder="按行为类型筛选">
                <el-option v-for="item in behaviorFilterOptions" :key="item" :label="item" :value="item" />
              </el-select>
              <el-select v-model="selectedRiskLevel" clearable placeholder="按风险等级筛选">
                <el-option v-for="item in riskFilterOptions" :key="item" :label="item" :value="item" />
              </el-select>
            </div>

            <el-select v-model="selectedSourceIp" clearable filterable placeholder="按源 IP / 流编号筛选">
              <el-option v-for="item in sourceIpFilterOptions" :key="item" :label="item" :value="item" />
            </el-select>

            <div class="inline-help">
              默认先展示前 10 条样本，明细数据按页从后端拉取，不再一次性加载整批记录。
            </div>
            <div v-if="recordsLoading" class="inline-help">正在加载当前页样本明细...</div>

            <div class="history-table-shell">
              <el-table class="history-table" :data="paginatedRecords" stripe row-key="sample_id" max-height="560">
                <el-table-column prop="sample_id" label="样本ID" width="90" />
                <el-table-column prop="prediction_label" label="分类结果" width="110" />
                <el-table-column prop="behavior_type" label="行为类型" width="160" />
                <el-table-column prop="family_label" label="家族/场景" width="140" />
                <el-table-column prop="risk_level" label="风险等级" width="100" />
                <el-table-column prop="attack_probability" label="攻击概率" min-width="120" />
                <el-table-column prop="source_ip" label="源IP/流编号" min-width="180" />
              </el-table>
            </div>

            <el-pagination
              class="pagination-bar"
              background
              layout="total, sizes, prev, pager, next, jumper"
              :total="recordsState?.filtered_total ?? 0"
              :current-page="detailCurrentPage"
              :page-size="detailPageSize"
              :page-sizes="[10, 20, 50]"
              @current-change="handleDetailPageChange"
              @size-change="handleDetailSizeChange"
            />
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { useRoute, useRouter } from "vue-router";
import axios from "axios";

import { apiClient } from "../api/client";
import HeatmapChart from "../components/HeatmapChart.vue";
import LineChart from "../components/LineChart.vue";
import PieChart from "../components/PieChart.vue";
import SectionPanel from "../components/SectionPanel.vue";
import SimpleBarChart from "../components/SimpleBarChart.vue";
import ConclusionCards from "../components/report/ConclusionCards.vue";
import InsightList from "../components/report/InsightList.vue";
import TaskReportHeader from "../components/report/TaskReportHeader.vue";
import {
  detectionStore,
  type ChartItem,
  type HistoryItem,
  type ModelOption,
  type RecordRow,
  type SummaryCard,
  type TaskType,
} from "../stores/detectionStore";

type InsightItem = {
  label: string;
  value: string;
};

type ComparePanelMetric = {
  label: string;
  value: string;
};

type CompareMetricRow = {
  label: string;
  left: string;
  right: string;
  delta: string;
  deltaTone: string;
};

type FeatureGapItem = {
  feature: string;
  attack_mean: number;
  normal_mean: number;
  gap: number;
};

type FilterOptions = {
  behavior_types: string[];
  risk_levels: string[];
  source_ips: string[];
};

type HeatmapData = {
  x_labels: string[];
  y_labels: string[];
  values: number[][];
};

type LinePoint = {
  label: string;
  value: number;
};

type AnalysisEntry = {
  task_id: string;
  model_key?: string | null;
  model_name?: string | null;
  threshold: number;
  high_risk_threshold: number;
  feature_scheme: string;
  features_used: string[];
  summary: SummaryCard;
  extraction_report: Record<string, unknown>;
  behavior_summary: ChartItem[];
  family_summary: ChartItem[];
  risk_summary: ChartItem[];
  source_ip_topn: Array<{ source_ip: string; attack_count: number }>;
  record_total: number;
  attack_probability_points: LinePoint[];
  heatmap: HeatmapData;
  filter_options: FilterOptions;
};

type CompareSummary = {
  compared_models: number;
  model_keys: string[];
  model_names: string[];
  min_attack_rate: number;
  max_attack_rate: number;
  attack_rate_gap: number;
};

type AnalysisTask = {
  task_id: string;
  created_at?: string | null;
  task_type: TaskType;
  input_mode: string;
  input_source_key?: string | null;
  filename: string;
  model_name?: string | null;
  feature_scheme: string;
  compare_summary?: CompareSummary | null;
  compare_results: AnalysisEntry[];
  detail?: AnalysisEntry | null;
};

type RecordsResponse = {
  task_id: string;
  task_type: TaskType;
  model_key?: string | null;
  page: number;
  page_size: number;
  total: number;
  filtered_total: number;
  filter_options: FilterOptions;
  records: RecordRow[];
};

const router = useRouter();
const route = useRoute();
const activeCompareModelKey = ref("");
const compareReferenceModelKey = ref("");
const activeSection = ref("overview");
const detailCurrentPage = ref(1);
const detailPageSize = ref(10);
const modelMetrics = ref<ModelOption[]>([]);
const selectedBehaviorType = ref("");
const selectedRiskLevel = ref("");
const selectedSourceIp = ref("");
const currentTask = ref<AnalysisTask | null>(null);
const recordsState = ref<RecordsResponse | null>(null);
const analysisLoading = ref(false);
const recordsLoading = ref(false);
let recordsAbortController: AbortController | null = null;

const recentHistory = computed(() => detectionStore.history.slice(0, 6));
const taskTypeLabel = computed(() =>
  currentTask.value?.task_type === "compare" ? "模型对比" : "标准检测",
);

const formatDateTime = (createdAt: string | null | undefined) => {
  if (!createdAt) {
    return "--";
  }
  const date = new Date(createdAt);
  if (Number.isNaN(date.getTime())) {
    return createdAt;
  }
  return `${date.toLocaleDateString()} ${date.toLocaleTimeString()}`;
};

const formatHistoryLine = (item: HistoryItem) => {
  const taskType = item.task_type === "compare" ? "模型对比" : "标准检测";
  const time = formatDateTime(item.created_at);
  return `${time} · ${taskType} · 攻击占比 ${item.attack_rate}%`;
};

const formattedCurrentTaskTime = computed(() => formatDateTime(currentTask.value?.created_at));

const compareModelOptions = computed(() =>
  (currentTask.value?.compare_results ?? []).map((item) => ({
    model_key: item.model_key ?? "",
    model_name: item.model_name ?? "未知模型",
  })),
);

const compareReferenceOptions = computed(() =>
  compareModelOptions.value.filter((item) => item.model_key !== activeCompareModelKey.value),
);

const selectedCompareResult = computed<AnalysisEntry | null>(() => {
  const results = currentTask.value?.compare_results ?? [];
  if (results.length === 0) {
    return null;
  }
  return results.find((item) => item.model_key === activeCompareModelKey.value) ?? results[0];
});

const compareReferenceResult = computed<AnalysisEntry | null>(() => {
  const results = currentTask.value?.compare_results ?? [];
  if (results.length < 2) {
    return null;
  }
  return results.find((item) => item.model_key === compareReferenceModelKey.value) ?? results.find((item) => item.model_key !== activeCompareModelKey.value) ?? null;
});

const detailResult = computed<AnalysisEntry | null>(() => {
  if (!currentTask.value) {
    return null;
  }
  if (currentTask.value.task_type === "compare") {
    return selectedCompareResult.value;
  }
  return currentTask.value.detail ?? null;
});

const extractionReport = computed<Record<string, unknown>>(() => detailResult.value?.extraction_report ?? {});

const modelMetricSnapshot = (modelKey?: string | null) => {
  const model = modelMetrics.value.find((metricItem) => metricItem.value === modelKey);
  return {
    accuracy: Number(model?.metrics?.accuracy ?? 0),
    precision: Number(model?.metrics?.precision ?? 0),
    recall: Number(model?.metrics?.recall ?? 0),
    f1: Number(model?.metrics?.f1_score ?? 0),
  };
};

const formatPercent = (value: number, digits = 2) => `${(value * 100).toFixed(digits)}%`;
const formatSigned = (value: number, suffix = "") => `${value >= 0 ? "+" : ""}${value.toFixed(2)}${suffix}`;

const buildComparePanelMetrics = (entry: AnalysisEntry): ComparePanelMetric[] => {
  const metrics = modelMetricSnapshot(entry.model_key);
  return [
    { label: "攻击占比", value: `${entry.summary.attack_rate}%` },
    { label: "高风险数", value: String(entry.summary.high_risk_count) },
    { label: "Accuracy", value: formatPercent(metrics.accuracy) },
    { label: "Recall", value: formatPercent(metrics.recall) },
    { label: "F1", value: formatPercent(metrics.f1) },
    { label: "主攻击行为", value: dominantAttackChartLabel(entry.behavior_summary, "无明显攻击行为") },
  ];
};

const comparePanels = computed(() => {
  if (!selectedCompareResult.value || !compareReferenceResult.value) {
    return [];
  }
  const currentEntry = selectedCompareResult.value;
  const referenceEntry = compareReferenceResult.value;
  return [
    {
      key: currentEntry.model_key ?? "current",
      role: "当前主视图",
      modelName: currentEntry.model_name ?? "未知模型",
      description: "作为当前分析主视图，下面的态势图与样本明细默认跟随这一个模型。",
      summary: currentEntry.summary,
      metrics: buildComparePanelMetrics(currentEntry),
      behaviorData: currentEntry.behavior_summary.slice(0, 5),
      familyData: currentEntry.family_summary.slice(0, 5),
    },
    {
      key: referenceEntry.model_key ?? "reference",
      role: "对照模型",
      modelName: referenceEntry.model_name ?? "未知模型",
      description: "用来和主视图模型并排比较，快速观察两者在检测结论与细分结构上的差异。",
      summary: referenceEntry.summary,
      metrics: buildComparePanelMetrics(referenceEntry),
      behaviorData: referenceEntry.behavior_summary.slice(0, 5),
      familyData: referenceEntry.family_summary.slice(0, 5),
    },
  ];
});

const compareAttackGapLabel = computed(() => {
  if (!selectedCompareResult.value || !compareReferenceResult.value) {
    return "--";
  }
  return formatSigned(selectedCompareResult.value.summary.attack_rate - compareReferenceResult.value.summary.attack_rate, "%");
});

const compareHighRiskGapLabel = computed(() => {
  if (!selectedCompareResult.value || !compareReferenceResult.value) {
    return "--";
  }
  return formatSigned(selectedCompareResult.value.summary.high_risk_count - compareReferenceResult.value.summary.high_risk_count);
});

const compareF1GapLabel = computed(() => {
  if (!selectedCompareResult.value || !compareReferenceResult.value) {
    return "--";
  }
  const currentMetrics = modelMetricSnapshot(selectedCompareResult.value.model_key);
  const referenceMetrics = modelMetricSnapshot(compareReferenceResult.value.model_key);
  return formatSigned((currentMetrics.f1 - referenceMetrics.f1) * 100, "%");
});

const compareMetricRows = computed<CompareMetricRow[]>(() => {
  if (!selectedCompareResult.value || !compareReferenceResult.value) {
    return [];
  }
  const currentEntry = selectedCompareResult.value;
  const referenceEntry = compareReferenceResult.value;
  const currentMetrics = modelMetricSnapshot(currentEntry.model_key);
  const referenceMetrics = modelMetricSnapshot(referenceEntry.model_key);

  const toTone = (value: number) => {
    if (value > 0) return "compare-matrix__delta--positive";
    if (value < 0) return "compare-matrix__delta--negative";
    return "";
  };

  return [
    {
      label: "攻击占比",
      left: `${currentEntry.summary.attack_rate}%`,
      right: `${referenceEntry.summary.attack_rate}%`,
      delta: formatSigned(currentEntry.summary.attack_rate - referenceEntry.summary.attack_rate, "%"),
      deltaTone: toTone(currentEntry.summary.attack_rate - referenceEntry.summary.attack_rate),
    },
    {
      label: "高风险数",
      left: String(currentEntry.summary.high_risk_count),
      right: String(referenceEntry.summary.high_risk_count),
      delta: formatSigned(currentEntry.summary.high_risk_count - referenceEntry.summary.high_risk_count),
      deltaTone: toTone(currentEntry.summary.high_risk_count - referenceEntry.summary.high_risk_count),
    },
    {
      label: "Accuracy",
      left: formatPercent(currentMetrics.accuracy),
      right: formatPercent(referenceMetrics.accuracy),
      delta: formatSigned((currentMetrics.accuracy - referenceMetrics.accuracy) * 100, "%"),
      deltaTone: toTone(currentMetrics.accuracy - referenceMetrics.accuracy),
    },
    {
      label: "Recall",
      left: formatPercent(currentMetrics.recall),
      right: formatPercent(referenceMetrics.recall),
      delta: formatSigned((currentMetrics.recall - referenceMetrics.recall) * 100, "%"),
      deltaTone: toTone(currentMetrics.recall - referenceMetrics.recall),
    },
    {
      label: "F1",
      left: formatPercent(currentMetrics.f1),
      right: formatPercent(referenceMetrics.f1),
      delta: formatSigned((currentMetrics.f1 - referenceMetrics.f1) * 100, "%"),
      deltaTone: toTone(currentMetrics.f1 - referenceMetrics.f1),
    },
    {
      label: "主攻击行为",
      left: dominantAttackChartLabel(currentEntry.behavior_summary, "无明显攻击行为"),
      right: dominantAttackChartLabel(referenceEntry.behavior_summary, "无明显攻击行为"),
      delta: currentEntry.behavior_summary.length === referenceEntry.behavior_summary.length ? "行为侧重不同" : "分布存在差异",
      deltaTone: "",
    },
  ];
});

const dominantChartLabel = (items: ChartItem[], fallback: string) => {
  if (!items.length) {
    return fallback;
  }
  const top = [...items].sort((left, right) => right.value - left.value)[0];
  return `${top.name} (${top.value})`;
};

const dominantAttackChartLabel = (items: ChartItem[], fallback: string) => {
  const attackItems = items.filter((item) => item.name !== "正常流量" && item.value > 0);
  if (!attackItems.length) {
    return fallback;
  }
  const top = [...attackItems].sort((left, right) => right.value - left.value)[0];
  return `${top.name} (${top.value})`;
};

const reportTitle = computed(() => {
  if (!detailResult.value || !currentTask.value) {
    return "威胁分析报告";
  }
  return `${currentTask.value.filename} · ${detailResult.value.model_name ?? "当前任务"}`;
});

const reportConclusion = computed(() => {
  if (!detailResult.value) {
    return "等待任务";
  }
  if (detailResult.value.summary.attack_rate >= 50) {
    return "当前任务判定为 Botnet 主导流量";
  }
  if (detailResult.value.summary.attack_count > 0) {
    return "检测到少量可疑攻击流量";
  }
  return "当前任务整体为正常流量";
});

const reportTone = computed<"danger" | "safe" | "neutral">(() => {
  if (!detailResult.value) {
    return "neutral";
  }
  if (detailResult.value.summary.attack_rate >= 50) {
    return "danger";
  }
  if (detailResult.value.summary.attack_count === 0) {
    return "safe";
  }
  return "neutral";
});

const reportSummary = computed(() => {
  if (!detailResult.value || !currentTask.value) {
    return "等待任务加载。";
  }
  return `任务时间 ${formattedCurrentTaskTime.value}，输入来源为 ${currentTask.value.input_mode === "sample" ? "内置样例" : "上传文件"}，当前特征方案为 ${detailResult.value.feature_scheme}。`;
});

const sourceIpChart = computed(() =>
  (detailResult.value?.source_ip_topn ?? []).map((item) => ({
    name: item.source_ip,
    value: item.attack_count,
  })),
);

const reportCards = computed(() => {
  if (!detailResult.value) {
    return [];
  }
  const hasAttackTraffic = detailResult.value.summary.attack_count > 0;
  return [
    {
      label: "最终结论",
      value: detailResult.value.summary.attack_rate >= 50 ? "Botnet 主导" : "非 Botnet 主导",
      hint: "按当前任务攻击占比判断",
    },
    {
      label: "攻击占比",
      value: `${detailResult.value.summary.attack_rate}%`,
      hint: `${detailResult.value.summary.attack_count}/${detailResult.value.summary.total} 条流量被判为攻击`,
    },
    {
      label: "高风险流量",
      value: String(detailResult.value.summary.high_risk_count),
      hint: `阈值 ${detailResult.value.high_risk_threshold}`,
    },
    {
      label: hasAttackTraffic ? "主攻击行为" : "主行为类型",
      value: hasAttackTraffic
        ? dominantAttackChartLabel(detailResult.value.behavior_summary, "无明显攻击行为")
        : dominantChartLabel(detailResult.value.behavior_summary, "正常流量"),
      hint: hasAttackTraffic ? "只在攻击流量里选主导行为，避免被正常流量数量压过去。" : "用于二级恶意行为分析",
    },
    {
      label: "主家族/场景",
      value: dominantChartLabel(detailResult.value.family_summary, "Normal"),
      hint: "用于展示 CTU 细粒度标签",
    },
    {
      label: "异常源定位",
      value: sourceIpChart.value[0]?.name ?? "无",
      hint: sourceIpChart.value[0] ? `异常次数 ${sourceIpChart.value[0].value}` : "未发现异常源",
    },
  ];
});

const attackNormalPie = computed(() => {
  if (!detailResult.value) {
    return [];
  }
  return [
    { name: "攻击流量", value: detailResult.value.summary.attack_count, color: "#d25565" },
    { name: "正常流量", value: detailResult.value.summary.normal_count, color: "#49a078" },
  ];
});

const riskPie = computed(() => detailResult.value?.risk_summary ?? []);
const confidenceBandPie = computed(() => {
  const raw = extractionReport.value.confidence_band_summary;
  if (!Array.isArray(raw)) {
    return [];
  }
  const palette = ["#1f6fb2", "#d88922", "#49a078"];
  return raw.map((item, index) => {
    const row = item as Record<string, unknown>;
    return {
      name: String(row.name ?? "未知"),
      value: Number(row.value ?? 0),
      color: palette[index % palette.length],
    };
  });
});

const attackProbabilityPoints = computed(() => detailResult.value?.attack_probability_points ?? []);

const featureGapItems = computed<FeatureGapItem[]>(() => {
  const raw = extractionReport.value.feature_gap_summary;
  if (!Array.isArray(raw)) {
    return [];
  }
  return raw.map((item) => {
    const row = item as Record<string, unknown>;
    return {
      feature: String(row.feature ?? "未知特征"),
      attack_mean: Number(row.attack_mean ?? 0),
      normal_mean: Number(row.normal_mean ?? 0),
      gap: Number(row.gap ?? 0),
    };
  });
});
const featureGapCategories = computed(() => featureGapItems.value.map((item) => item.feature));
const featureGapSeries = computed(() => [
  {
    name: "攻击均值",
    values: featureGapItems.value.map((item) => item.attack_mean),
    color: "#d25565",
  },
  {
    name: "正常均值",
    values: featureGapItems.value.map((item) => item.normal_mean),
    color: "#49a078",
  },
]);

const decisionReasonSummary = computed<InsightItem[]>(() => {
  const raw = extractionReport.value.decision_reason_summary;
  if (!Array.isArray(raw)) {
    return [];
  }
  return raw.map((item) => {
    const row = item as Record<string, unknown>;
    return {
      label: String(row.label ?? "系统结论"),
      value: String(row.value ?? ""),
    };
  });
});
const analysisWarnings = computed(() => {
  const raw = extractionReport.value.analysis_warnings;
  if (!Array.isArray(raw)) {
    return [];
  }
  return raw.map((item) => String(item));
});

const heatmapXLabels = computed(() => detailResult.value?.heatmap.x_labels ?? []);
const heatmapYLabels = computed(() => detailResult.value?.heatmap.y_labels ?? []);
const heatmapValues = computed(() => detailResult.value?.heatmap.values ?? []);

const behaviorFilterOptions = computed(
  () => recordsState.value?.filter_options.behavior_types ?? detailResult.value?.filter_options.behavior_types ?? [],
);
const riskFilterOptions = computed(
  () => recordsState.value?.filter_options.risk_levels ?? detailResult.value?.filter_options.risk_levels ?? [],
);
const sourceIpFilterOptions = computed(
  () => recordsState.value?.filter_options.source_ips ?? detailResult.value?.filter_options.source_ips ?? [],
);
const paginatedRecords = computed(() => recordsState.value?.records ?? []);

const handleTaskSelection = (taskId: string) => {
  if (taskId && taskId !== currentTask.value?.task_id) {
    void router.push({ path: "/analysis", query: { taskId } });
  }
};

const handleDetailPageChange = (page: number) => {
  detailCurrentPage.value = page;
};

const handleDetailSizeChange = (size: number) => {
  detailPageSize.value = size;
  detailCurrentPage.value = 1;
};

const loadHistory = async () => {
  try {
    const { data } = await apiClient.get("/results");
    detectionStore.history = data;
  } catch (error) {
    ElMessage.error("历史结果加载失败。");
  }
};

const loadModels = async () => {
  try {
    const { data } = await apiClient.get("/models");
    modelMetrics.value = data.map((item: Record<string, unknown>) => ({
      label: String(item.name),
      value: String(item.key),
      available: Boolean(item.available),
      featureScheme: String(item.feature_scheme),
      metrics: (item.metrics ?? {}) as Record<string, string>,
    }));
  } catch (error) {
    modelMetrics.value = [];
  }
};

const resetDetailFilters = () => {
  selectedBehaviorType.value = "";
  selectedRiskLevel.value = "";
  selectedSourceIp.value = "";
  detailCurrentPage.value = 1;
};

const loadDetailRecords = async () => {
  if (!currentTask.value || !detailResult.value) {
    recordsState.value = null;
    return;
  }

  recordsAbortController?.abort();
  const controller = new AbortController();
  recordsAbortController = controller;
  recordsLoading.value = true;

  try {
    const params: Record<string, string | number> = {
      page: detailCurrentPage.value,
      page_size: detailPageSize.value,
    };
    if (selectedBehaviorType.value) params.behavior_type = selectedBehaviorType.value;
    if (selectedRiskLevel.value) params.risk_level = selectedRiskLevel.value;
    if (selectedSourceIp.value) params.source_ip = selectedSourceIp.value;
    if (currentTask.value.task_type === "compare" && detailResult.value.model_key) {
      params.model_key = detailResult.value.model_key;
    }
    const { data } = await apiClient.get(`/results/${currentTask.value.task_id}/records`, {
      params,
      signal: controller.signal,
      timeout: 120000,
    });
    recordsState.value = data as RecordsResponse;
  } catch (error) {
    if (axios.isAxiosError(error) && error.code === "ERR_CANCELED") {
      return;
    }
    ElMessage.error("样本明细加载失败。");
  } finally {
    if (recordsAbortController === controller) {
      recordsAbortController = null;
    }
    recordsLoading.value = false;
  }
};

const loadTask = async (taskId: string) => {
  analysisLoading.value = true;
  try {
    const { data } = await apiClient.get(`/results/${taskId}/analysis`, { timeout: 120000 });
    currentTask.value = data as AnalysisTask;
    activeSection.value = "overview";
    resetDetailFilters();
    if (currentTask.value.task_type === "compare") {
      activeCompareModelKey.value = currentTask.value.compare_results[0]?.model_key ?? "";
      compareReferenceModelKey.value = currentTask.value.compare_results[1]?.model_key
        ?? currentTask.value.compare_results.find((item) => item.model_key !== activeCompareModelKey.value)?.model_key
        ?? "";
    } else {
      activeCompareModelKey.value = "";
      compareReferenceModelKey.value = "";
    }
    await loadDetailRecords();
  } catch (error) {
    ElMessage.error("任务分析加载失败。");
  } finally {
    analysisLoading.value = false;
  }
};

watch(
  () => [activeCompareModelKey.value, selectedBehaviorType.value, selectedRiskLevel.value, selectedSourceIp.value],
  () => {
    detailCurrentPage.value = 1;
  },
);

watch(
  () => [activeCompareModelKey.value, currentTask.value?.task_id],
  () => {
    if (!currentTask.value || currentTask.value.task_type !== "compare") {
      compareReferenceModelKey.value = "";
      return;
    }
    if (
      !compareReferenceModelKey.value ||
      compareReferenceModelKey.value === activeCompareModelKey.value ||
      !currentTask.value.compare_results.some((item) => item.model_key === compareReferenceModelKey.value)
    ) {
      compareReferenceModelKey.value = currentTask.value.compare_results.find((item) => item.model_key !== activeCompareModelKey.value)?.model_key ?? "";
    }
  },
  { immediate: true },
);

watch(
  () => [detailCurrentPage.value, detailPageSize.value, activeCompareModelKey.value, selectedBehaviorType.value, selectedRiskLevel.value, selectedSourceIp.value],
  () => {
    if (!currentTask.value || !detailResult.value) {
      return;
    }
    void loadDetailRecords();
  },
);

onMounted(async () => {
  await Promise.all([loadHistory(), loadModels()]);
  const initialTaskId = String(route.query.taskId ?? detectionStore.lastResult?.task_id ?? detectionStore.history[0]?.task_id ?? "");
  if (initialTaskId) {
    await loadTask(initialTaskId);
  }
});

watch(
  () => route.query.taskId,
  (taskId) => {
    if (!taskId) {
      return;
    }
    const normalizedTaskId = String(taskId);
    if (normalizedTaskId && normalizedTaskId !== currentTask.value?.task_id) {
      void loadTask(normalizedTaskId);
    }
  },
);

onBeforeUnmount(() => {
  recordsAbortController?.abort();
  recordsAbortController = null;
});
</script>
