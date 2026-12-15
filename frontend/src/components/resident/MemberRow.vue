<template>
  <li class="flex min-w-0 items-center gap-3 py-3">
    <span
      class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-navy-line bg-navy-soft text-sm font-semibold text-navy"
      aria-hidden="true"
    >
      {{ initials }}
    </span>
    <span class="min-w-0 flex-1">
      <span class="block truncate text-[15px] font-semibold text-ink">{{ name }}</span>
      <span v-if="meta" class="mt-0.5 block truncate text-sm text-ink-muted">{{ meta }}</span>
      <span v-if="occupation" class="mt-0.5 block truncate text-sm text-ink-muted">Occupation: {{ occupation }}</span>
    </span>
    <slot />
  </li>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, required: true },
  meta: { type: String, default: '' },
  occupation: { type: String, default: '' },
})

const initials = computed(() =>
  String(props.name || '?')
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase(),
)
</script>
