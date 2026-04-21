<template>
  <div class="bar-chart">
    <div v-for="item in normalizedData" :key="item.name" class="bar-chart__row">
      <div class="bar-chart__label">
        <span>{{ item.name }}</span>
        <strong>{{ item.value }}</strong>
      </div>
      <div class="bar-chart__track">
        <div class="bar-chart__fill" :style="{ width: `${item.percent}%` }" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  data: Array<{ name: string; value: number }>;
}>();

const normalizedData = computed(() => {
  const maxValue = props.data.reduce((max, item) => Math.max(max, item.value), 0);
  return props.data.map((item) => ({
    ...item,
    percent: maxValue > 0 ? Math.max((item.value / maxValue) * 100, 6) : 0,
  }));
});
</script>
