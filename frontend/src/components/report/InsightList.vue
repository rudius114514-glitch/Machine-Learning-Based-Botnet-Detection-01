<template>
  <div class="analysis-list">
    <div v-for="item in items" :key="item.label" class="analysis-item">
      <div class="analysis-item__title">{{ item.label }}</div>
      <div class="analysis-item__text">{{ item.value }}</div>
    </div>

    <div v-if="warnings.length" class="warning-list">
      <div class="warning-list__title">系统提示</div>
      <div v-for="warning in warnings" :key="warning" class="warning-list__item">
        {{ warning }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  items: Array<{
    label: string;
    value: string;
  }>;
  warnings: string[];
}>();
</script>
