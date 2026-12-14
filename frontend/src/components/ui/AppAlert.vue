<template>
  <div :class="['flex items-start gap-3 rounded-lg border px-4 py-3', toneClass]" :role="role">
    <svg v-if="tone === 'danger'" class="mt-0.5 h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path stroke-linecap="round" d="M12 8v4m0 4h.01" />
    </svg>
    <svg v-else-if="tone === 'ok'" class="mt-0.5 h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path stroke-linecap="round" stroke-linejoin="round" d="m8.5 12 2.5 2.5 4.5-5" />
    </svg>
    <svg v-else class="mt-0.5 h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" />
    </svg>

    <div class="min-w-0 flex-1">
      <p v-if="title" class="text-sm font-semibold">{{ title }}</p>
      <div :class="[title ? 'mt-0.5' : '', 'text-sm leading-relaxed']">
        <slot />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  /** danger | ok | ochre | info | neutral */
  tone: { type: String, default: 'danger' },
  title: { type: String, default: '' },
  role: { type: String, default: 'alert' },
})

const tones = {
  danger: 'border-danger-line bg-danger-soft text-danger',
  ok: 'border-ok-line bg-ok-soft text-ok',
  ochre: 'border-ochre-line bg-ochre-soft text-ochre-strong',
  info: 'border-info-line bg-info-soft text-info',
  neutral: 'border-line bg-sunken text-ink-secondary',
}

const toneClass = computed(() => tones[props.tone] || tones.danger)
</script>
