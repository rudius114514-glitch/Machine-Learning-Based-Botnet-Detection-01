<template>
  <div class="chart-card">
    <div class="chart-card__canvas">
      <svg :viewBox="`0 0 ${size} ${size}`" class="chart-svg">
        <circle
          v-if="total <= 0"
          :cx="center"
          :cy="center"
          :r="radius"
          fill="none"
          stroke="rgba(17, 35, 63, 0.08)"
          :stroke-width="strokeWidth"
        />
        <circle
          v-for="segment in segments"
          :key="segment.name"
          :cx="center"
          :cy="center"
          :r="radius"
          fill="none"
          :stroke="segment.color"
          :stroke-width="strokeWidth"
          :stroke-dasharray="segment.dashArray"
          :stroke-dashoffset="segment.dashOffset"
          :transform="`rotate(-90 ${center} ${center})`"
          stroke-linecap="butt"
        />
        <circle
          v-if="donut"
          :cx="center"
          :cy="center"
          :r="innerRadius"
          fill="white"
        />
        <text :x="center" :y="center - 4" text-anchor="middle" class="pie-chart__total">
          {{ total }}
        </text>
        <text :x="center" :y="center + 16" text-anchor="middle" class="pie-chart__caption">
          {{ centerLabel }}
        </text>
      </svg>
    </div>

    <div class="chart-legend">
      <div v-for="segment in segments" :key="segment.name" class="chart-legend__item">
        <span class="chart-legend__swatch" :style="{ background: segment.color }" />
        <span class="chart-legend__label">{{ segment.name }}</span>
        <strong class="chart-legend__value">{{ segment.value }}</strong>
        <span class="chart-legend__meta">{{ segment.percent.toFixed(1) }}%</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

type PieItem = {
  name: string;
  value: number;
  color?: string;
};

const props = withDefaults(defineProps<{
  data: PieItem[];
  centerLabel?: string;
  donut?: boolean;
}>(), {
  centerLabel: "总量",
  donut: true,
});

const palette = ["#d88922", "#1f6fb2", "#49a078", "#d25565", "#7455d9", "#e0a800"];
const size = 220;
const center = size / 2;
const radius = 74;
const innerRadius = 44;
const strokeWidth = 28;

const total = computed(() => props.data.reduce((sum, item) => sum + item.value, 0));
const circumference = 2 * Math.PI * radius;

const segments = computed(() => {
  let accumulated = 0;
  return props.data.map((item, index) => {
    const percent = total.value > 0 ? (item.value / total.value) * 100 : 0;
    const arc = (percent / 100) * circumference;
    const dashOffset = circumference - accumulated;
    accumulated += arc;
    return {
      ...item,
      percent,
      color: item.color ?? palette[index % palette.length],
      dashArray: `${arc} ${circumference - arc}`,
      dashOffset,
    };
  });
});
</script>
