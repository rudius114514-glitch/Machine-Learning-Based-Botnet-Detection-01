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
      <g v-for="group in groups" :key="group.category">
        <rect
          v-for="bar in group.bars"
          :key="`${group.category}-${bar.name}`"
          :x="bar.x"
          :y="bar.y"
          :width="barWidth"
          :height="bar.height"
          :fill="bar.color"
          rx="6"
        />
        <text
          :x="group.labelX"
          :y="height - 10"
          text-anchor="middle"
          class="chart-axis"
        >
          {{ group.category }}
        </text>
      </g>
      <text
        v-for="tick in yTicks"
        :key="`${tick.value}-axis`"
        :x="paddingLeft - 10"
        :y="tick.y + 4"
        text-anchor="end"
        class="chart-axis"
      >
        {{ tick.label }}
      </text>
    </svg>

    <div class="chart-legend chart-legend--wrap">
      <div v-for="seriesItem in normalizedSeries" :key="seriesItem.name" class="chart-legend__item">
        <span class="chart-legend__swatch" :style="{ background: seriesItem.color }" />
        <span class="chart-legend__label">{{ seriesItem.name }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

type SeriesItem = {
  name: string;
  values: number[];
  color?: string;
};

const props = defineProps<{
  categories: string[];
  series: SeriesItem[];
}>();

const palette = ["#d88922", "#1f6fb2", "#49a078", "#d25565", "#7455d9"];
const width = 540;
const height = 260;
const paddingLeft = 44;
const paddingRight = 18;
const paddingTop = 18;
const paddingBottom = 36;

const normalizedSeries = computed(() =>
  props.series.map((item, index) => ({
    ...item,
    color: item.color ?? palette[index % palette.length],
  })),
);

const maxValue = computed(() =>
  Math.max(...normalizedSeries.value.flatMap((item) => item.values), 1),
);

const barWidth = computed(() => {
  const drawableWidth = width - paddingLeft - paddingRight;
  const groupWidth = drawableWidth / Math.max(props.categories.length, 1);
  return Math.max(Math.min((groupWidth - 12) / Math.max(normalizedSeries.value.length, 1), 26), 10);
});

const groups = computed(() => {
  const drawableWidth = width - paddingLeft - paddingRight;
  const drawableHeight = height - paddingTop - paddingBottom;
  const groupWidth = drawableWidth / Math.max(props.categories.length, 1);
  return props.categories.map((category, categoryIndex) => {
    const groupX = paddingLeft + categoryIndex * groupWidth;
    const bars = normalizedSeries.value.map((seriesItem, seriesIndex) => {
      const value = seriesItem.values[categoryIndex] ?? 0;
      const barHeight = (value / maxValue.value) * drawableHeight;
      return {
        name: seriesItem.name,
        color: seriesItem.color,
        x: groupX + 6 + seriesIndex * barWidth.value,
        y: paddingTop + drawableHeight - barHeight,
        height: barHeight,
      };
    });
    return {
      category,
      labelX: groupX + groupWidth / 2,
      bars,
    };
  });
});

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
