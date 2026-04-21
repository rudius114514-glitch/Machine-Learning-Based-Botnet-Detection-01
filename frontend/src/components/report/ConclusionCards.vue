<template>
  <div class="report-card-grid">
    <div v-for="card in cards" :key="card.label" class="report-card">
      <div class="report-card__label">{{ card.label }}</div>
      <div class="report-card__value">{{ card.value }}</div>
      <div v-if="card.hint" class="report-card__hint">{{ card.hint }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  cards: Array<{
    label: string;
    value: string;
    hint?: string;
  }>;
}>();
</script>
