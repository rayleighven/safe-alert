<template>
  <span :class="['inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold leading-none', tone]" role="note">
    <span class="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
    {{ label }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  /** 'emergency' | 'advisory' | 'info' — see services/announcementUrgency.js */
  urgency: { type: String, default: 'info' },
})

const tones = {
  emergency: 'border-danger-line bg-danger-soft text-danger',
  advisory: 'border-ochre-line bg-ochre-soft text-ochre-strong',
  info: 'border-line bg-sunken text-ink-muted',
}

const labels = {
  emergency: 'Emergency',
  advisory: 'Advisory',
  info: 'Update',
}

const tone = computed(() => tones[props.urgency] || tones.info)
const label = computed(() => labels[props.urgency] || labels.info)
</script>
