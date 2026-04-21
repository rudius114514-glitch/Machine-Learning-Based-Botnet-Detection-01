<template>
  <div class="chart-card">
    <svg :viewBox="`0 0 ${size} ${size}`" class="chart-svg">
      <polygon
        v-for="ring in rings"
        :key="ring.level"
        :points="ring.points"
        fill="none"
        stroke="rgba(17, 35, 63, 0.08)"
      />
      <line
        v-for="axis in axes"
        :key="axis.name"
        :x1="center"
        :y1="center"
        :x2="axis.x"
        :y2="axis.y"
        class="chart-grid"
      />
      <polygon
        v-for="seriesItem in polygons"
        :key="seriesItem.name"
        :points="seriesItem.points"
        :fill="seriesItem.fill"
        :stroke="seriesItem.color"
        stroke-width="2"
      />
      <text
        v-for="axis in axes"
        :key="`${axis.name}-label`"
        :x="axis.labelX"
        :y="axis.labelY"
        text-anchor="middle"
        class="chart-axis"
      >
        {{ axis.name }}
      </text>
    </svg>

    <div class="chart-legend chart-legend--wrap">
      <div v-for="seriesItem in polygons" :key="`${seriesItem.name}-legend`" class="chart-legend__item">
        <span class="chart-legend__swatch" :style="{ background: seriesItem.color }" />
        <span class="chart-legend__label">{{ seriesItem.name }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

type RadarSeries = {
  name: string;
  values: number[];
  color?: string;
};

const props = defineProps<{
  indicators: string[];
  series: RadarSeries[];
}>();

const palette = ["#1f6fb2", "#d88922", "#49a078", "#d25565"];
const size = 260;
const center = size / 2;
const radius = 82;

const angleFor = (index: number) => (Math.PI * 2 * index) / props.indicators.length - Math.PI / 2;

const axes = computed(() =>
  props.indicators.map((name, index) => {
    const angle = angleFor(index);
    const x = center + Math.cos(angle) * radius;
    const y = center + Math.sin(angle) * radius;
    const labelX = center + Math.cos(angle) * (radius + 22);
    const labelY = center + Math.sin(angle) * (radius + 22);
    return { name, x, y, labelX, labelY };
  }),
);

const rings = computed(() =>
  Array.from({ length: 4 }, (_, ringIndex) => {
    const ratio = (ringIndex + 1) / 4;
    const points = props.indicators
      .map((_, index) => {
        const angle = angleFor(index);
        const x = center + Math.cos(angle) * radius * ratio;
        const y = center + Math.sin(angle) * radius * ratio;
        return `${x},${y}`;
      })
      .join(" ");
    return { level: ringIndex + 1, points };
  }),
);

const polygons = computed(() =>
  props.series.map((item, index) => {
    const color = item.color ?? palette[index % palette.length];
    const fill = `${color}33`;
    const points = item.values
      .map((value, valueIndex) => {
        const angle = angleFor(valueIndex);
        const scaled = Math.max(Math.min(value, 100), 0) / 100;
        const x = center + Math.cos(angle) * radius * scaled;
        const y = center + Math.sin(angle) * radius * scaled;
        return `${x},${y}`;
      })
      .join(" ");
    return { ...item, color, fill, points };
  }),
);
</script>
