<template>
  <span :class="[baseClass, toneClass]">
    <span v-if="dot" :class="dotClass" class="h-1.5 w-1.5 shrink-0 rounded-full" aria-hidden="true" />
    <slot />
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  /** neutral | navy | ochre | ok | danger | info */
  tone: { type: String, default: 'neutral' },
  dot: { type: Boolean, default: false },
})

const baseClass =
  'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-semibold leading-none'

const tones = {
  neutral: 'border-line bg-sunken text-ink-muted',
  navy: 'border-navy-line bg-navy-soft text-navy',
  ochre: 'border-ochre-line bg-ochre-soft text-ochre-strong',
  ok: 'border-ok-line bg-ok-soft text-ok',
  danger: 'border-danger-line bg-danger-soft text-danger',
  info: 'border-info-line bg-info-soft text-info',
}

const dots = {
  neutral: 'bg-ink-faint',
  navy: 'bg-navy',
  ochre: 'bg-ochre',
  ok: 'bg-ok',
  danger: 'bg-danger',
  info: 'bg-info',
}

const toneClass = computed(() => tones[props.tone] || tones.neutral)
const dotClass = computed(() => dots[props.tone] || dots.neutral)
</script>
