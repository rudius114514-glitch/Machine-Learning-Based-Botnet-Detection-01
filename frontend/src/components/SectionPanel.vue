<template>
  <section class="panel">
    <div class="panel__head">
      <div>
        <div class="panel__title">{{ title }}</div>
        <div v-if="description" class="panel__description">{{ description }}</div>
      </div>
      <slot name="extra" />
    </div>
    <div class="panel__body">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
defineProps<{
  title: string;
  description?: string;
}>();
</script>
