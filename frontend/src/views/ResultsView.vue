<template>
  <div class="page">
    <div class="page-header">
      <h2>任务记录</h2>
      <p>集中查看历史任务，支持搜索、跳转到威胁分析页，以及导出任务结果。</p>
    </div>

    <SectionPanel title="历史任务" description="按文件名、模型名或任务 ID 搜索历史任务，并在表格内完成浏览。">
      <div class="result-stack">
        <div class="results-toolbar">
          <div class="results-toolbar__search">
            <div class="results-toolbar__title">任务检索</div>
            <el-input
              v-model="searchKeyword"
              clearable
              placeholder="搜索文件名 / 模型名 / 任务 ID"
            />
            <div class="inline-help">支持模糊匹配，点击“查看分析”会直接进入威胁分析页。</div>
          </div>

          <div class="results-summary-grid">
            <div class="results-summary-card">
              <div class="results-summary-card__label">历史任务数</div>
              <div class="results-summary-card__value">{{ detectionStore.history.length }}</div>
            </div>
            <div class="results-summary-card">
              <div class="results-summary-card__label">当前匹配数</div>
              <div class="results-summary-card__value">{{ filteredHistory.length }}</div>
            </div>
            <div class="results-summary-card">
              <div class="results-summary-card__label">最近任务时间</div>
              <div class="results-summary-card__value results-summary-card__value--small">
                {{ latestTaskTime }}
              </div>
            </div>
          </div>
        </div>

        <div class="results-table-shell">
          <div class="results-table-shell__header">
            <span>历史任务列表</span>
            <span class="inline-help">表格区域支持独立纵向与横向滚动</span>
          </div>
          <el-table
            :data="filteredHistory"
            row-key="task_id"
            stripe
            max-height="560"
            style="min-width: 1120px"
            empty-text="暂无匹配的历史任务"
          >
            <el-table-column label="时间" min-width="170">
              <template #default="{ row }">
                {{ formatDateTime(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="任务类型" width="120">
              <template #default="{ row }">
                {{ row.task_type === "compare" ? "模型对比" : "标准检测" }}
              </template>
            </el-table-column>
            <el-table-column prop="task_id" label="任务 ID" min-width="220" />
            <el-table-column prop="filename" label="文件名" min-width="220" />
            <el-table-column prop="model_name" label="模型名" min-width="180" />
            <el-table-column prop="feature_scheme" label="特征方案" width="120" />
            <el-table-column label="攻击占比" width="110">
              <template #default="{ row }">
                {{ row.attack_rate }}%
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <div class="results-actions results-actions--compact">
                  <el-button link type="warning" size="small" @click="openThreatAnalysis(row.task_id)">分析</el-button>
                  <el-button link type="success" size="small" @click="downloadCsv(row.task_id)">下载</el-button>
                  <el-button
                    link
                    type="danger"
                    size="small"
                    :loading="deletingTaskId === row.task_id"
                    @click="removeTask(row.task_id)"
                  >
                    删除
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </SectionPanel>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { useRouter } from "vue-router";

import { apiClient } from "../api/client";
import SectionPanel from "../components/SectionPanel.vue";
import { detectionStore } from "../stores/detectionStore";

const router = useRouter();
const searchKeyword = ref("");
const deletingTaskId = ref("");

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

const filteredHistory = computed(() => {
  const keyword = searchKeyword.value.trim().toLowerCase();
  if (!keyword) {
    return detectionStore.history;
  }

  return detectionStore.history.filter((item) => {
    const taskId = String(item.task_id ?? "").toLowerCase();
    const filename = String(item.filename ?? "").toLowerCase();
    const modelName = String(item.model_name ?? "").toLowerCase();

    return taskId.includes(keyword) || filename.includes(keyword) || modelName.includes(keyword);
  });
});

const latestTaskTime = computed(() => formatDateTime(detectionStore.history[0]?.created_at));

const loadHistory = async () => {
  try {
    const { data } = await apiClient.get("/results");
    detectionStore.history = data;
  } catch (error) {
    ElMessage.error("历史结果加载失败。");
  }
};

const openThreatAnalysis = async (taskId: string) => {
  try {
    await router.push({ path: "/analysis", query: { taskId } });
  } catch (error) {
    ElMessage.error("任务加载失败。");
  }
};

const downloadCsv = async (taskId: string) => {
  try {
    const response = await apiClient.get(`/export/${taskId}`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(response.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = `botnet_result_${taskId}.csv`;
    link.click();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    ElMessage.error("结果导出失败。");
  }
};

const removeTask = async (taskId: string) => {
  const target = detectionStore.history.find((item) => item.task_id === taskId) ?? null;
  if (!target) {
    return;
  }
  try {
    await ElMessageBox.confirm("删除后该历史任务将无法在系统中继续查看，是否继续？", "删除历史任务", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
    deletingTaskId.value = taskId;
    detectionStore.history = detectionStore.history.filter((item) => item.task_id !== taskId);
    if (detectionStore.lastResult?.task_id === taskId) {
      detectionStore.lastResult = null;
    }
    await apiClient.delete(`/results/${taskId}`);
    ElMessage.success("历史任务已删除。");
  } catch (error) {
    if (error === "cancel") {
      return;
    }
    detectionStore.history = [target, ...detectionStore.history].sort((left, right) =>
      String(right.created_at ?? "").localeCompare(String(left.created_at ?? "")),
    );
    ElMessage.error("删除历史任务失败。");
  } finally {
    if (deletingTaskId.value === taskId) {
      deletingTaskId.value = "";
    }
  }
};

onMounted(() => {
  void loadHistory();
});
</script>

<style scoped>
.results-toolbar {
  display: grid;
  gap: 18px;
}

.results-toolbar__search {
  display: grid;
  gap: 10px;
  padding: 18px;
  background: linear-gradient(135deg, rgba(15, 23, 42, 0.03), rgba(14, 165, 233, 0.08));
  border: 1px solid var(--line-soft);
  border-radius: 18px;
}

.results-toolbar__title {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-main);
}

.results-summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
}

.results-summary-card {
  padding: 16px 18px;
  border: 1px solid var(--line-soft);
  border-radius: 18px;
  background: rgba(17, 35, 63, 0.04);
}

.results-summary-card__label {
  font-size: 13px;
  color: var(--text-soft);
}

.results-summary-card__value {
  margin-top: 8px;
  font-size: 24px;
  font-weight: 700;
  color: var(--text-main);
}

.results-summary-card__value--small {
  font-size: 15px;
  line-height: 1.5;
}

.results-table-shell {
  border: 1px solid var(--line-soft);
  border-radius: 18px;
  overflow: auto;
  background: rgba(255, 255, 255, 0.78);
}

.results-table-shell__header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 14px 18px;
  border-bottom: 1px solid var(--line-soft);
  background: rgba(17, 35, 63, 0.04);
  color: var(--text-main);
  font-weight: 700;
}

.results-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.results-actions--compact {
  justify-content: flex-start;
  gap: 2px;
}

@media (max-width: 768px) {
  .results-table-shell__header {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
