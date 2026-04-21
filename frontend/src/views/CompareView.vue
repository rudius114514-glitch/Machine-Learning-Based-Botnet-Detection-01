<template>
  <div class="page">
    <div class="page-header">
      <h2>模型对比</h2>
      <p>展示后端返回的模型指标与当前可用状态，为系统内模型切换提供依据。</p>
    </div>

    <SectionPanel title="模型指标对比" description="当前指标来自训练 notebook，状态来自后端模型注册表。">
      <el-table :data="rows" stripe v-loading="loading">
        <el-table-column prop="name" label="模型" />
        <el-table-column prop="feature_scheme" label="特征方案" width="120" />
        <el-table-column prop="accuracy" label="Accuracy" />
        <el-table-column prop="precision" label="Precision" />
        <el-table-column prop="recall" label="Recall" />
        <el-table-column prop="f1_score" label="F1-Score" />
        <el-table-column prop="status" label="系统状态" width="140" />
      </el-table>
    </SectionPanel>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage } from "element-plus";

import { apiClient } from "../api/client";
import SectionPanel from "../components/SectionPanel.vue";

const loading = ref(false);
const rows = ref<Array<Record<string, string | number>>>([]);

const loadModelMetrics = async () => {
  loading.value = true;
  try {
    const { data } = await apiClient.get("/models");
    rows.value = data.map((item: Record<string, unknown>) => ({
      name: String(item.name),
      feature_scheme: String(item.feature_scheme),
      accuracy: item.metrics ? String((item.metrics as Record<string, unknown>).accuracy ?? "--") : "--",
      precision: item.metrics ? String((item.metrics as Record<string, unknown>).precision ?? "--") : "--",
      recall: item.metrics ? String((item.metrics as Record<string, unknown>).recall ?? "--") : "--",
      f1_score: item.metrics ? String((item.metrics as Record<string, unknown>).f1_score ?? "--") : "--",
      status: item.available ? "可用" : "待补齐",
    }));
  } catch (error) {
    ElMessage.error("模型指标加载失败。");
  } finally {
    loading.value = false;
  }
};

onMounted(() => {
  void loadModelMetrics();
});
</script>
