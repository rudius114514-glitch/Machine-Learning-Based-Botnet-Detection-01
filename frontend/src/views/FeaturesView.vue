<template>
  <div class="page">
    <div class="page-header">
      <h2>特征分析</h2>
      <p>读取后端特征方案定义，展示默认 Top20 与 57 维基线特征体系。</p>
    </div>

    <div class="content-grid">
      <SectionPanel
        v-for="scheme in featureSchemes"
        :key="scheme.key"
        :title="scheme.name"
        :description="`${scheme.description} 当前共 ${scheme.feature_count} 个特征。`"
      >
        <div class="tag-wall">
          <span class="tag" v-for="feature in scheme.features" :key="feature">{{ feature }}</span>
        </div>
      </SectionPanel>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage } from "element-plus";

import { apiClient } from "../api/client";
import SectionPanel from "../components/SectionPanel.vue";

type FeatureScheme = {
  key: string;
  name: string;
  description: string;
  feature_count: number;
  features: string[];
};

const featureSchemes = ref<FeatureScheme[]>([]);

const loadFeatures = async () => {
  try {
    const { data } = await apiClient.get("/features");
    featureSchemes.value = data;
  } catch (error) {
    ElMessage.error("特征方案加载失败。");
  }
};

onMounted(() => {
  void loadFeatures();
});
</script>
