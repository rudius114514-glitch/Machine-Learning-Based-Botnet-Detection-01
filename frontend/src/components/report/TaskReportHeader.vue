<template>
  <div class="report-header">
    <div>
      <div class="report-header__eyebrow">Detection Report</div>
      <div class="report-header__title">{{ title }}</div>
      <div class="report-header__summary">{{ summary }}</div>
    </div>
    <div class="report-header__conclusion" :class="toneClass">{{ conclusion }}</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  title: string;
  summary: string;
  conclusion: string;
  tone?: "danger" | "safe" | "neutral";
}>();

const toneClass = computed(() => `report-header__conclusion--${props.tone ?? "neutral"}`);
</script>
