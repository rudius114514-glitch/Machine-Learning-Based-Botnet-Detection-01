<template>
  <div class="chart-card chart-card--scroll">
    <div class="heatmap">
      <div class="heatmap__corner" />
      <div
        v-for="column in xLabels"
        :key="`${column}-head`"
        class="heatmap__header"
      >
        {{ column }}
      </div>
      <template v-for="row in normalizedRows" :key="row.label">
        <div class="heatmap__row-label">{{ row.label }}</div>
        <div
          v-for="cell in row.cells"
          :key="`${row.label}-${cell.label}`"
          class="heatmap__cell"
          :style="{ background: cell.background }"
        >
          {{ cell.value }}
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  xLabels: string[];
  yLabels: string[];
  values: number[][];
}>();

const maxValue = computed(() =>
  Math.max(...props.values.flatMap((row) => row), 1),
);

const normalizedRows = computed(() =>
  props.yLabels.map((label, rowIndex) => ({
    label,
    cells: props.xLabels.map((columnLabel, columnIndex) => {
      const value = props.values[rowIndex]?.[columnIndex] ?? 0;
      const alpha = 0.08 + (value / maxValue.value) * 0.72;
      return {
        label: columnLabel,
        value,
        background: `rgba(31, 111, 178, ${alpha.toFixed(2)})`,
      };
    }),
  })),
);
</script>
