<template>
  <div class="chart-card">
    <svg :viewBox="`0 0 ${width} ${height}`" class="chart-svg">
      <line
        v-for="tick in yTicks"
        :key="tick.value"
        :x1="paddingLeft"
        :x2="width - paddingRight"
        :y1="tick.y"
        :y2="tick.y"
        class="chart-grid"
      />
      <g v-for="seriesItem in normalizedSeries" :key="seriesItem.name">
        <polyline
          :points="seriesItem.points"
          fill="none"
          :stroke="seriesItem.color"
          stroke-width="3"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <circle
          v-for="point in seriesItem.pointItems"
          :key="`${seriesItem.name}-${point.label}`"
          :cx="point.x"
          :cy="point.y"
          r="3.5"
          :fill="seriesItem.color"
        />
      </g>
      <text
        v-for="tick in yTicks"
        :key="`${tick.value}-label`"
        :x="paddingLeft - 10"
        :y="tick.y + 4"
        text-anchor="end"
        class="chart-axis"
      >
        {{ tick.label }}
      </text>
      <text
        v-for="point in xPoints"
        :key="`${point.label}-x`"
        :x="point.x"
        :y="height - 8"
        text-anchor="middle"
        class="chart-axis"
      >
        {{ point.shortLabel }}
      </text>
    </svg>

    <div class="chart-legend chart-legend--wrap">
      <div v-for="seriesItem in normalizedSeries" :key="`${seriesItem.name}-legend`" class="chart-legend__item">
        <span class="chart-legend__swatch" :style="{ background: seriesItem.color }" />
        <span class="chart-legend__label">{{ seriesItem.name }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

type MultiSeriesItem = {
  name: string;
  values: number[];
  color?: string;
};

const props = defineProps<{
  labels: string[];
  series: MultiSeriesItem[];
}>();

const palette = ["#1f6fb2", "#d88922", "#49a078", "#d25565", "#7455d9"];
const width = 540;
const height = 260;
const paddingLeft = 46;
const paddingRight = 18;
const paddingTop = 18;
const paddingBottom = 34;

const maxValue = computed(() =>
  Math.max(...props.series.flatMap((item) => item.values), 1),
);

const xPoints = computed(() => {
  const drawableWidth = width - paddingLeft - paddingRight;
  return props.labels.map((label, index) => {
    const x = props.labels.length > 1
      ? paddingLeft + (drawableWidth * index) / (props.labels.length - 1)
      : paddingLeft + drawableWidth / 2;
    return {
      label,
      x,
      shortLabel: label.length > 8 ? label.slice(0, 8) : label,
    };
  });
});

const normalizedSeries = computed(() =>
  props.series.map((item, index) => {
    const color = item.color ?? palette[index % palette.length];
    const pointItems = item.values.map((value, valueIndex) => {
      const drawableHeight = height - paddingTop - paddingBottom;
      const x = xPoints.value[valueIndex]?.x ?? paddingLeft;
      const y = paddingTop + drawableHeight - (value / maxValue.value) * drawableHeight;
      return {
        x,
        y,
        label: props.labels[valueIndex] ?? `${valueIndex + 1}`,
      };
    });
    return {
      ...item,
      color,
      pointItems,
      points: pointItems.map((point) => `${point.x},${point.y}`).join(" "),
    };
  }),
);

const yTicks = computed(() => {
  const drawableHeight = height - paddingTop - paddingBottom;
  return Array.from({ length: 5 }, (_, index) => {
    const value = (maxValue.value * (4 - index)) / 4;
    const y = paddingTop + (drawableHeight * index) / 4;
    return {
      value,
      y,
      label: maxValue.value <= 1 ? value.toFixed(2) : Math.round(value).toString(),
    };
  });
});
</script>
