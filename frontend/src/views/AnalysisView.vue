<template>
  <div class="page">
    <div class="page-header">
      <h2>攻击画像分析</h2>
      <p>以攻击行为类型为主标签，辅以家族/场景标签，展示最近一次检测任务的真实分析结果。</p>
    </div>

    <div v-if="detectionStore.lastResult" class="content-grid">
      <SectionPanel title="二级分析引擎说明" description="用于答辩时解释当前行为细分分析的实现方式。">
        <div class="tag-wall">
          <span class="tag">
            推理来源：{{ detectionStore.lastResult.extraction_report.behavior_inference_source }}
          </span>
          <span class="tag">
            二级模型：{{ detectionStore.lastResult.extraction_report.behavior_model_name }}
          </span>
          <span class="tag">
            模型可用：{{ detectionStore.lastResult.extraction_report.behavior_model_available ? "是" : "否" }}
          </span>
        </div>
        <div class="tag-wall" style="margin-top: 12px;">
          <span
            class="tag"
            v-for="(value, key) in sourceBreakdown"
            :key="String(key)"
          >
            {{ key }}：{{ value }}
          </span>
        </div>
      </SectionPanel>

      <SectionPanel title="攻击行为类型分布">
        <el-table :data="detectionStore.lastResult.behavior_summary" stripe>
          <el-table-column prop="name" label="行为类型" />
          <el-table-column prop="value" label="数量" />
        </el-table>
      </SectionPanel>

      <SectionPanel title="家族/场景标签分布">
        <el-table :data="detectionStore.lastResult.family_summary" stripe>
          <el-table-column prop="name" label="家族/场景" />
          <el-table-column prop="value" label="数量" />
        </el-table>
      </SectionPanel>

      <SectionPanel title="风险等级分布">
        <el-table :data="detectionStore.lastResult.risk_summary" stripe>
          <el-table-column prop="name" label="风险等级" />
          <el-table-column prop="value" label="数量" />
        </el-table>
      </SectionPanel>

      <SectionPanel title="异常源 IP TopN">
        <el-table :data="detectionStore.lastResult.source_ip_topn" stripe>
          <el-table-column prop="source_ip" label="源IP/流编号" />
          <el-table-column prop="attack_count" label="异常次数" />
        </el-table>
      </SectionPanel>
    </div>

    <SectionPanel
      v-else
      title="等待检测结果"
      description="先在“流量检测”页面执行一次样例或上传检测，这里会自动展示最近任务的攻击画像。"
    >
      <div class="empty-state">当前还没有可分析的检测结果。</div>
    </SectionPanel>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

import SectionPanel from "../components/SectionPanel.vue";
import { detectionStore } from "../stores/detectionStore";

const sourceBreakdown = computed(() => {
  if (!detectionStore.lastResult) {
    return {};
  }
  const raw = detectionStore.lastResult.extraction_report.ctu_behavior_source_breakdown;
  if (!raw || typeof raw !== "object") {
    return {};
  }
  return raw as Record<string, number>;
});
</script>
