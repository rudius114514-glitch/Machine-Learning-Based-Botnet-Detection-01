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
      <polyline
        v-if="polylinePoints"
        :points="polylinePoints"
        fill="none"
        :stroke="strokeColor"
        stroke-width="3"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <circle
        v-for="point in normalizedPoints"
        :key="point.label"
        :cx="point.x"
        :cy="point.y"
        r="4"
        :fill="strokeColor"
      />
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
        v-for="point in normalizedPoints"
        :key="`${point.label}-x`"
        :x="point.x"
        :y="height - 8"
        text-anchor="middle"
        class="chart-axis"
      >
        {{ point.shortLabel }}
      </text>
    </svg>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

type LinePoint = {
  label: string;
  value: number;
};

const props = withDefaults(defineProps<{
  points: LinePoint[];
  color?: string;
}>(), {
  color: "#1f6fb2",
});

const width = 520;
const height = 240;
const paddingLeft = 46;
const paddingRight = 18;
const paddingTop = 18;
const paddingBottom = 34;
const strokeColor = props.color;

const maxValue = computed(() => Math.max(...props.points.map((item) => item.value), 1));

const normalizedPoints = computed(() => {
  const drawableWidth = width - paddingLeft - paddingRight;
  const drawableHeight = height - paddingTop - paddingBottom;
  return props.points.map((item, index) => {
    const x = props.points.length > 1
      ? paddingLeft + (drawableWidth * index) / (props.points.length - 1)
      : paddingLeft + drawableWidth / 2;
    const y = paddingTop + drawableHeight - (item.value / maxValue.value) * drawableHeight;
    return {
      ...item,
      x,
      y,
      shortLabel: item.label.length > 8 ? item.label.slice(0, 8) : item.label,
    };
  });
});

const polylinePoints = computed(() =>
  normalizedPoints.value.map((item) => `${item.x},${item.y}`).join(" "),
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
