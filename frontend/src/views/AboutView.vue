<template>
  <div class="page">
    <div class="page-header">
      <h2>系统说明</h2>
      <p>这里集中放系统架构、检测框架、检测流程与数据集说明，避免占用首页主工作区。</p>
    </div>

    <div class="content-grid">
      <SectionPanel title="系统架构">
        <ul class="steps">
          <li>前端：Vue 3 + Element Plus</li>
          <li>后端：FastAPI</li>
          <li>算法层：一级 Botnet 二分类 + 二级行为细分分析</li>
          <li>数据层：CTU 流量样例、模型文件、标签映射表</li>
        </ul>
      </SectionPanel>

      <SectionPanel title="检测框架">
        <ul class="steps">
          <li>阶段1：判定流量是否属于 Botnet</li>
          <li>阶段2：对恶意流量进行攻击行为类型分析</li>
          <li>输出：风险等级、行为类型、家族/场景、异常源IP统计</li>
        </ul>
      </SectionPanel>

      <SectionPanel title="检测流程">
        <ol class="steps">
          <li>选择样例或上传流量特征文件</li>
          <li>设置模型、特征方案、阈值与对比模式</li>
          <li>执行检测并生成结果任务</li>
          <li>查看摘要、可视化图表、明细与历史任务</li>
        </ol>
      </SectionPanel>

      <SectionPanel title="说明">
        <ul class="steps">
          <li>内置样例采用演示一致性模式，确保攻击样例与正常样例结果清晰可解释</li>
          <li>上传文件模式保留真实模型推理结果，便于论文实验与系统演示区分</li>
          <li>模型对比已经并入检测页，不再作为独立业务入口</li>
        </ul>
      </SectionPanel>
    </div>
  </div>
</template>

<script setup lang="ts">
import SectionPanel from "../components/SectionPanel.vue";
</script>
