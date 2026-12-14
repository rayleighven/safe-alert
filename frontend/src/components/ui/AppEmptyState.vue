<template>
  <div class="flex flex-col items-center justify-center rounded-lg border border-dashed border-line-strong bg-sunken/60 px-6 py-12 text-center">
    <div v-if="$slots.icon" class="mb-4 flex h-12 w-12 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted">
      <slot name="icon" />
    </div>
    <h2 class="text-lg font-semibold tracking-tight text-ink">{{ title }}</h2>
    <p v-if="description" class="mt-1.5 max-w-md text-base leading-relaxed text-ink-muted">{{ description }}</p>
    <div v-if="$slots.action" class="mt-5">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
})
</script>
