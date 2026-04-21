<template>
  <div class="page">
    <div class="page-header">
      <h2>流量检测</h2>
      <p>面向日常使用的正式检测入口。这里专注于提交流量、切换模型和生成检测任务，实验调参与阈值扫描交给实验评估模块。</p>
    </div>

    <div v-if="presetNotice" class="evaluation-tip evaluation-tip--info">
      <div class="evaluation-tip__header">
        <div>
          <div class="evaluation-tip__eyebrow">Preset Strategy</div>
          <div class="evaluation-tip__title">已应用实验评估策略</div>
          <div class="evaluation-tip__description">{{ presetNotice }}</div>
        </div>
        <div class="evaluation-tip__badge">快速开始</div>
      </div>
    </div>

    <div class="content-grid">
      <SectionPanel title="检测配置" description="正式检测入口固定使用系统当前正式特征方案；如果要试别的特征方案，请去实验评估模块。">
        <template #extra>
          <el-button text type="primary" @click="benchmarkVisible = true">查看模型基准</el-button>
        </template>

        <el-form label-position="top" class="form-grid">
          <el-form-item label="数据来源">
            <el-radio-group v-model="form.inputMode">
              <el-radio-button label="sample">内置样例</el-radio-button>
              <el-radio-button label="upload">上传文件</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="检测模式">
            <el-radio-group v-model="form.detectMode">
              <el-radio-button label="single">单模型检测</el-radio-button>
              <el-radio-button label="compare">模型对比</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="选择模型" v-if="form.detectMode === 'single'">
            <el-select v-model="form.modelKey" placeholder="请选择模型">
              <el-option
                v-for="item in formalModels"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <div class="inline-help">{{ currentModelModeHelp }}</div>
          </el-form-item>

          <el-form-item label="对比模型" v-else>
            <el-select v-model="form.compareModelKeys" multiple placeholder="请选择用于对比的模型">
              <el-option
                v-for="item in compareCompatibleModels"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <div class="inline-help">{{ compareModeHelp }}</div>
          </el-form-item>

          <el-form-item label="正式特征方案">
            <el-input :model-value="officialFeatureSchemeLabel" readonly />
            <div class="inline-help">{{ currentFeatureSchemeHelp }}</div>
          </el-form-item>

          <el-form-item label="内置样例" v-if="form.inputMode === 'sample'">
            <el-select v-model="form.sampleKey" placeholder="请选择样例">
              <el-option
                v-for="item in samples"
                :key="item.key"
                :label="`${item.name}（${item.filename}）`"
                :value="item.key"
              />
            </el-select>
            <div v-if="currentSample" class="inline-help">{{ currentSample.description }}</div>
          </el-form-item>

          <el-form-item label="攻击判定阈值">
            <el-slider v-model="form.threshold" :step="0.01" :min="0.1" :max="0.99" show-input />
          </el-form-item>

          <el-form-item label="高危阈值">
            <el-slider
              v-model="form.highRiskThreshold"
              :step="0.01"
              :min="0.5"
              :max="0.99"
              show-input
            />
          </el-form-item>

          <el-form-item label="流量文件" v-if="form.inputMode === 'upload'">
            <el-upload
              drag
              :auto-upload="false"
              :show-file-list="true"
              :limit="1"
              :on-change="handleFileChange"
              :before-upload="preventAutoUpload"
            >
              <el-icon><UploadFilled /></el-icon>
              <div class="upload-copy">拖拽文件到此处，或点击选择 CSV/TXT 文件</div>
            </el-upload>
          </el-form-item>

          <el-form-item>
            <div class="action-row">
              <el-button type="primary" :loading="detecting" @click="submitDetection">开始检测</el-button>
              <el-button plain @click="refreshLookups">刷新配置</el-button>
            </div>
          </el-form-item>
        </el-form>
      </SectionPanel>

      <SectionPanel title="使用路径" description="把正式检测、威胁分析和模型实验拆开之后，系统的主流程会更自然。">
        <ul class="steps">
          <li>标准检测：生成正式检测任务，适合日常使用、答辩展示和系统演示。</li>
          <li>模型对比：对同一份流量生成一个对比任务，便于比较不同模型输出差异。</li>
          <li>威胁分析：检测完成后进入威胁分析模块，查看行为细分、风险画像和源 IP 关联。</li>
          <li>实验评估：如果想验证阈值合理性或做模型实验，请前往独立的实验评估模块。</li>
        </ul>
        <div class="result-stack" style="margin-top: 16px;">
          <div class="tag-wall">
            <span class="tag">当前模式：{{ form.detectMode === "compare" ? "模型对比" : "单模型检测" }}</span>
            <span class="tag">攻击阈值：{{ form.threshold.toFixed(2) }}</span>
            <span class="tag">高危阈值：{{ form.highRiskThreshold.toFixed(2) }}</span>
            <span class="tag">特征方案：{{ officialFeatureSchemeLabel }}</span>
          </div>
          <div class="inline-help">{{ detectionPlanSummary }}</div>
          <div v-if="strategyRecommendation" class="analysis-item">
            <div class="analysis-item__title">系统默认策略</div>
            <div class="analysis-item__text">
              {{ strategyRecommendation.strategy_summary }}
            </div>
          </div>
          <div v-if="uploadPreview" class="analysis-item">
            <div class="analysis-item__title">上传文件预检查</div>
            <div class="analysis-item__text">
              {{ uploadPreview.filename }} · {{ uploadPreview.rows }} 行 · {{ uploadPreview.columns.length }} 列
            </div>
          </div>
        </div>
        <div class="action-row" style="margin-top: 16px;">
          <el-button plain @click="router.push('/evaluation')">前往实验评估</el-button>
        </div>
      </SectionPanel>
    </div>

    <SectionPanel
      v-if="detectionStore.lastResult"
      title="最近提交任务"
      description="检测成功后保留任务回执，后续可去威胁分析或任务记录继续查看。"
    >
      <div class="tag-wall">
        <span class="tag">任务ID：{{ detectionStore.lastResult.task_id }}</span>
        <span class="tag">类型：{{ detectionStore.lastResult.task_type === "compare" ? "模型对比" : "单模型检测" }}</span>
        <span class="tag">文件：{{ detectionStore.lastResult.filename }}</span>
        <span class="tag">特征：{{ detectionStore.lastResult.feature_scheme }}</span>
      </div>
      <div class="inline-help">
        {{
          detectionStore.lastResult.task_type === "compare"
            ? `本次任务已保存 ${detectionStore.lastResult.compare_summary?.compared_models ?? 0} 个模型的对比结果。`
            : "本次任务已写入历史记录。"
        }}
      </div>
      <div class="action-row" style="margin-top: 16px;">
        <el-button type="primary" @click="router.push('/results')">前往任务记录</el-button>
      </div>
    </SectionPanel>

    <el-drawer v-model="benchmarkVisible" title="模型基准与可用状态" size="50%">
      <div class="result-stack">
        <SectionPanel title="模型指标柱状图" description="直接比较不同模型在 Accuracy / Precision / Recall / F1 上的表现。">
          <GroupedBarChart :categories="benchmarkCategories" :series="benchmarkSeries" />
        </SectionPanel>

        <SectionPanel title="当前模型能力雷达图" description="围绕当前单模型检测所选模型展示综合指标轮廓。">
          <RadarChart
            :indicators="['Accuracy', 'Precision', 'Recall', 'F1']"
            :series="selectedModelRadarSeries"
          />
        </SectionPanel>
      </div>

      <el-table :data="modelBenchmarks" stripe>
        <el-table-column prop="name" label="模型" />
        <el-table-column prop="featureScheme" label="特征方案" width="120" />
        <el-table-column prop="accuracy" label="Accuracy" />
        <el-table-column prop="precision" label="Precision" />
        <el-table-column prop="recall" label="Recall" />
        <el-table-column prop="f1Score" label="F1-Score" />
        <el-table-column prop="status" label="状态" width="120" />
      </el-table>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { UploadFilled } from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import axios from "axios";
import type { UploadFile, UploadRawFile } from "element-plus";

import { apiClient } from "../api/client";
import GroupedBarChart from "../components/GroupedBarChart.vue";
import RadarChart from "../components/RadarChart.vue";
import SectionPanel from "../components/SectionPanel.vue";
import { detectionStore, type DetectionResult, type ModelOption, type SampleOption } from "../stores/detectionStore";

type ModelBenchmark = {
  name: string;
  featureScheme: string;
  accuracy: string;
  precision: string;
  recall: string;
  f1Score: string;
  status: string;
};

type StrategyRecommendationResponse = {
  strategy_summary: string;
  default_strategy: {
    model_key: string;
    model_name: string;
    feature_scheme: string;
  };
};

type UploadPreview = {
  filename: string;
  rows: number;
  columns: string[];
  preview: Array<Record<string, unknown>>;
};

const router = useRouter();
const route = useRoute();
const form = reactive({
  inputMode: "sample",
  detectMode: "single",
  modelKey: "random_forest",
  compareModelKeys: ["random_forest", "logistic_regression"],
  featureScheme: "top20",
  sampleKey: "ctu13_attack",
  threshold: 0.5,
  highRiskThreshold: 0.85,
});

const models = ref<ModelOption[]>([]);
const samples = ref<SampleOption[]>([]);
const selectedFile = ref<File | null>(null);
const detecting = ref(false);
const benchmarkVisible = ref(false);
const strategyRecommendation = ref<StrategyRecommendationResponse | null>(null);
const uploadPreview = ref<UploadPreview | null>(null);

const availableModels = computed(() => models.value.filter((item) => item.available));
const officialFeatureScheme = computed(() => strategyRecommendation.value?.default_strategy.feature_scheme ?? "top20");
const officialFeatureSchemeLabel = computed(() =>
  officialFeatureScheme.value === "full57" ? "57维基线特征" : "Top20 关键特征",
);
const formalModels = computed(() =>
  availableModels.value.filter((item) => item.featureScheme === officialFeatureScheme.value),
);
const currentSample = computed(() => samples.value.find((item) => item.key === form.sampleKey) ?? null);
const currentSingleModel = computed(
  () => formalModels.value.find((item) => item.value === form.modelKey) ?? null,
);
const compareCompatibleModels = computed(() =>
  formalModels.value,
);
const currentFeatureSchemeHelp = computed(() =>
  officialFeatureScheme.value === "top20"
    ? "正式检测当前固定使用 Top20 关键特征。若要比较别的特征方案，请前往实验评估模块。"
    : "正式检测当前固定使用 57维基线特征。若要切到别的特征方案，需要先完成对应模型训练。"
);
const currentModelModeHelp = computed(() =>
  formalModels.value.length > 1
    ? "这里只展示已按当前正式特征方案完成训练的模型，避免出现模型和特征不匹配。"
    : "当前正式特征方案下只有 1 个已训练完成的模型，因此正式检测暂时固定使用它。",
);
const compareModeHelp = computed(() =>
  compareCompatibleModels.value.length >= 2
    ? "对比模式只允许比较当前正式特征方案下已经完成训练的模型。"
    : "当前正式特征方案下可用模型不足 2 个，暂时无法进行正式模型对比；如需更多模型，请先补齐同特征方案训练。",
);
const modelBenchmarks = computed<ModelBenchmark[]>(() =>
  models.value.map((item) => ({
    name: item.label.replace("（当前不可用）", ""),
    featureScheme: item.featureScheme,
    accuracy: item.metrics?.accuracy ?? "--",
    precision: item.metrics?.precision ?? "--",
    recall: item.metrics?.recall ?? "--",
    f1Score: item.metrics?.f1_score ?? "--",
    status: item.available ? "可用" : "待补齐",
  })),
);
const benchmarkCategories = computed(() =>
  availableModels.value.map((item) => item.label.replace("（当前不可用）", "")),
);
const benchmarkSeries = computed(() => [
  {
    name: "Accuracy",
    values: availableModels.value.map((item) => Number(item.metrics?.accuracy ?? 0)),
    color: "#1f6fb2",
  },
  {
    name: "Precision",
    values: availableModels.value.map((item) => Number(item.metrics?.precision ?? 0)),
    color: "#49a078",
  },
  {
    name: "Recall",
    values: availableModels.value.map((item) => Number(item.metrics?.recall ?? 0)),
    color: "#d25565",
  },
  {
    name: "F1",
    values: availableModels.value.map((item) => Number(item.metrics?.f1_score ?? 0)),
    color: "#d88922",
  },
]);
const selectedModelRadarSeries = computed(() => {
  const model = currentSingleModel.value ?? availableModels.value[0] ?? null;
  if (!model) {
    return [];
  }
  return [
    {
      name: model.label.replace("（当前不可用）", ""),
      values: [
        Number(model.metrics?.accuracy ?? 0),
        Number(model.metrics?.precision ?? 0),
        Number(model.metrics?.recall ?? 0),
        Number(model.metrics?.f1_score ?? 0),
      ],
      color: "#d88922",
    },
  ];
});

const parseNumberQuery = (value: unknown) => {
  if (typeof value !== "string") {
    return null;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

const presetNotice = computed(() => {
  if (route.query.source !== "evaluation") {
    return "";
  }
  const modelName =
    availableModels.value.find((item) => item.value === route.query.modelKey)?.label?.replace("（当前不可用）", "") ??
    (typeof route.query.modelKey === "string" ? route.query.modelKey : "当前策略");
  const threshold = typeof route.query.threshold === "string" ? route.query.threshold : "--";
  const featureScheme = typeof route.query.featureScheme === "string" ? route.query.featureScheme : form.featureScheme;
  return `已带入 ${modelName}、${featureScheme}、攻击阈值 ${threshold}，你可以直接提交正式检测任务。`;
});

const detectionPlanSummary = computed(() => {
  const targetModel =
    form.detectMode === "single"
      ? currentSingleModel.value?.label?.replace("（当前不可用）", "") ?? form.modelKey
      : `${form.compareModelKeys.length || compareCompatibleModels.value.length} 个模型对比`;
  const sampleSummary =
    form.inputMode === "sample"
      ? currentSample.value?.name ?? form.sampleKey
      : uploadPreview.value?.filename ?? "待上传文件";
  return `你将使用 ${targetModel}、${officialFeatureSchemeLabel.value}、攻击阈值 ${form.threshold.toFixed(2)} 对 ${sampleSummary} 发起正式检测。`;
});

const preventAutoUpload = () => false;

const handleFileChange = async (uploadFile: UploadFile) => {
  selectedFile.value = (uploadFile.raw as UploadRawFile | undefined) ?? null;
  uploadPreview.value = null;
  if (!selectedFile.value) {
    return;
  }
  try {
    const formData = new FormData();
    formData.append("file", selectedFile.value);
    const { data } = await apiClient.post("/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    uploadPreview.value = data as UploadPreview;
  } catch (error) {
    uploadPreview.value = null;
    ElMessage.warning("文件预检查失败，仍可继续检测，但建议确认输入格式。");
  }
};

const loadModels = async () => {
  const { data } = await apiClient.get("/models");
  models.value = data.map((item: Record<string, unknown>) => ({
    label: `${String(item.name)}${item.available ? "" : "（当前不可用）"}`,
    value: String(item.key),
    available: Boolean(item.available),
    featureScheme: String(item.feature_scheme),
    metrics: (item.metrics ?? {}) as Record<string, string>,
  }));

  if (!availableModels.value.find((item) => item.value === form.modelKey) && availableModels.value[0]) {
    form.modelKey = (formalModels.value[0] ?? availableModels.value[0]).value;
  }
  if (formalModels.value[0] && !formalModels.value.find((item) => item.value === form.modelKey)) {
    form.modelKey = formalModels.value[0].value;
  }
};

const loadSamples = async () => {
  const { data } = await apiClient.get("/samples");
  samples.value = data;
};

const loadHistory = async () => {
  const { data } = await apiClient.get("/results");
  detectionStore.history = data;
};

const loadStrategyRecommendation = async () => {
  const { data } = await apiClient.get("/strategy/recommendation");
  strategyRecommendation.value = data as StrategyRecommendationResponse;
};

const refreshLookups = async () => {
  try {
    await Promise.all([loadModels(), loadSamples(), loadHistory(), loadStrategyRecommendation()]);
    ElMessage.success("配置已刷新。");
  } catch (error) {
    ElMessage.error("配置刷新失败，请确认后端服务已启动。");
  }
};

const applyEvaluationPreset = () => {
  if (route.query.source !== "evaluation") {
    return;
  }

  const inputMode = route.query.inputMode;
  if (inputMode === "sample" || inputMode === "upload") {
    form.inputMode = inputMode;
  }

  const modelKey = route.query.modelKey;
  if (typeof modelKey === "string" && availableModels.value.some((item) => item.value === modelKey)) {
    form.detectMode = "single";
    form.modelKey = modelKey;
  }

  const featureScheme = route.query.featureScheme;
  if (
    (featureScheme === "top20" || featureScheme === "full57") &&
    featureScheme !== officialFeatureScheme.value
  ) {
    ElMessage.info("正式检测入口已固定为当前正式特征方案，其他特征方案请在实验评估中使用。");
  }

  const threshold = parseNumberQuery(route.query.threshold);
  if (threshold !== null && threshold >= 0.1 && threshold <= 0.99) {
    form.threshold = threshold;
  }

  const highRiskThreshold = parseNumberQuery(route.query.highRiskThreshold);
  if (highRiskThreshold !== null && highRiskThreshold >= 0.5 && highRiskThreshold <= 0.99) {
    form.highRiskThreshold = highRiskThreshold;
  }

  const sampleKey = route.query.sampleKey;
  if (typeof sampleKey === "string" && samples.value.some((item) => item.key === sampleKey)) {
    form.sampleKey = sampleKey;
  }
};

const buildSingleRequest = () => {
  const singleFeatureScheme = currentSingleModel.value?.featureScheme ?? officialFeatureScheme.value;
  const formData = new FormData();
  formData.append("threshold", String(form.threshold));
  formData.append("high_risk_threshold", String(form.highRiskThreshold));
  formData.append("feature_scheme", singleFeatureScheme);
  formData.append("top_n", "10");

  if (form.inputMode === "sample") {
    formData.append("sample_key", form.sampleKey);
    formData.append("model_key", form.modelKey);
    return { url: "/detect/sample", payload: formData, multipart: false };
  }

  formData.append("file", selectedFile.value as Blob);
  formData.append("model_key", form.modelKey);
  return { url: "/detect/full", payload: formData, multipart: true };
};

const buildCompareRequest = () => {
  const modelKeys =
    form.compareModelKeys.length > 0
      ? form.compareModelKeys
      : compareCompatibleModels.value.map((item) => item.value);

  const formData = new FormData();
  formData.append("input_mode", form.inputMode);
  formData.append("threshold", String(form.threshold));
  formData.append("high_risk_threshold", String(form.highRiskThreshold));
  formData.append("feature_scheme", officialFeatureScheme.value);
  formData.append("top_n", "10");
  modelKeys.forEach((item) => formData.append("model_keys", item));

  if (form.inputMode === "sample") {
    formData.append("sample_key", form.sampleKey);
    return { url: "/detect/compare", payload: formData, multipart: false };
  }

  formData.append("file", selectedFile.value as Blob);
  return { url: "/detect/compare", payload: formData, multipart: true };
};

const submitDetection = async () => {
  if (form.inputMode === "upload" && !selectedFile.value) {
    ElMessage.warning("请先选择一个流量文件。");
    return;
  }
  if (form.detectMode === "compare" && compareCompatibleModels.value.length === 0) {
    ElMessage.warning("当前特征方案下没有可用于对比的模型。");
    return;
  }
  if (form.detectMode === "compare" && compareCompatibleModels.value.length < 2) {
    ElMessage.warning("当前正式特征方案下可用模型不足 2 个，暂时无法进行正式模型对比。");
    return;
  }

  detecting.value = true;
  try {
    const request = form.detectMode === "single" ? buildSingleRequest() : buildCompareRequest();
    const response = await apiClient.post(request.url, request.payload, request.multipart ? {
      headers: { "Content-Type": "multipart/form-data" },
    } : undefined);
    detectionStore.lastResult = response.data as DetectionResult;
    await loadHistory();
    ElMessage.success("检测完成，正在跳转威胁分析。");
    await router.push({ path: "/analysis", query: { taskId: detectionStore.lastResult.task_id } });
  } catch (error) {
    const detail =
      axios.isAxiosError(error) && error.response?.data?.detail
        ? String(error.response.data.detail)
        : "请检查后端服务或输入参数。";
    ElMessage.error(`检测失败：${detail}`);
  } finally {
    detecting.value = false;
  }
};

onMounted(() => {
  void (async () => {
    await refreshLookups();
    applyEvaluationPreset();
  })();
});

watch(
  () => form.modelKey,
  (modelKey) => {
    const model = formalModels.value.find((item) => item.value === modelKey);
    if (model && form.detectMode === "single") {
      form.featureScheme = model.featureScheme;
    }
  },
);

watch(
  () => officialFeatureScheme.value,
  () => {
    form.featureScheme = officialFeatureScheme.value;
    if (formalModels.value[0] && !formalModels.value.find((item) => item.value === form.modelKey)) {
      form.modelKey = formalModels.value[0].value;
    }
    form.compareModelKeys = compareCompatibleModels.value.map((item) => item.value);
  },
  { immediate: true },
);
</script>
