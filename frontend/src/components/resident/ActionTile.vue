<template>
  <component
    :is="tag"
    v-bind="bindings"
    class="group flex min-h-[56px] w-full items-center gap-3 rounded-xl border border-line bg-surface px-4 py-3 text-left transition-colors duration-150 hover:border-line-strong hover:bg-sunken focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
    @click="$emit('click', $event)"
  >
    <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-navy-soft text-navy" aria-hidden="true">
      <slot name="icon" />
    </span>
    <span class="min-w-0 flex-1">
      <span class="block text-[15px] font-semibold leading-snug text-ink">{{ label }}</span>
      <span v-if="description" class="mt-0.5 block text-sm leading-snug text-ink-muted">{{ description }}</span>
    </span>
    <span class="shrink-0 text-ink-faint transition-transform duration-150 group-hover:translate-x-0.5" aria-hidden="true">→</span>
  </component>
</template>

<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

const props = defineProps({
  label: { type: String, required: true },
  description: { type: String, default: '' },
  to: { type: [String, Object], default: null },
  href: { type: String, default: null },
})

defineEmits(['click'])

const tag = computed(() => (props.to ? RouterLink : props.href ? 'a' : 'button'))

const bindings = computed(() => {
  if (props.to) return { to: props.to }
  if (props.href) return { href: props.href, target: '_blank', rel: 'noopener noreferrer' }
  return { type: 'button' }
})
</script>
