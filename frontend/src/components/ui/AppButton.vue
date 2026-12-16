<template>
  <component
    :is="tag"
    v-bind="bindings"
    :class="['sa-button', baseClass, variantClass, sizeClass, block && 'w-full']"
    :aria-disabled="disabled || loading ? 'true' : undefined"
    :tabindex="tag !== 'button' && (disabled || loading) ? -1 : undefined"
  >
    <span
      v-if="loading"
      class="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"
      aria-hidden="true"
    />
    <slot />
  </component>
</template>

<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

const props = defineProps({
  /** primary | secondary | ghost | subtle | danger | ochre */
  variant: { type: String, default: 'primary' },
  /** md (48px) | sm (40px) | icon (48px square) */
  size: { type: String, default: 'md' },
  type: { type: String, default: 'button' },
  disabled: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  block: { type: Boolean, default: false },
  /** RouterLink target; renders an anchor when provided. */
  to: { type: [String, Object], default: null },
  href: { type: String, default: null },
})

const tag = computed(() => (props.to ? RouterLink : props.href ? 'a' : 'button'))

const bindings = computed(() => {
  if (props.to) return { to: props.to }
  if (props.href) return { href: props.href }
  return { type: props.type, disabled: props.disabled || props.loading }
})

const baseClass =
  'inline-flex items-center justify-center gap-2 rounded-md font-semibold tracking-tight transition-[background-color,border-color,color,box-shadow,transform] duration-150 ease-out select-none ' +
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)] ' +
  'disabled:cursor-not-allowed disabled:opacity-55'

const variants = {
  primary: 'bg-navy text-ink-inverse shadow-card hover:bg-navy-hover active:translate-y-px',
  secondary: 'border border-line-strong bg-surface text-ink hover:border-ink-faint hover:bg-sunken',
  ghost: 'text-ink-secondary hover:bg-sunken hover:text-ink',
  subtle: 'bg-navy-soft text-navy hover:bg-navy-line',
  danger: 'bg-danger text-ink-inverse shadow-card hover:bg-danger-hover active:translate-y-px',
  ochre: 'bg-ochre text-ink-inverse shadow-card hover:bg-ochre-strong active:translate-y-px',
}

const sizes = {
  md: 'min-h-tap px-5 text-sm',
  sm: 'min-h-10 px-3.5 text-sm',
  icon: 'min-h-tap min-w-tap px-0 text-sm',
}

const variantClass = computed(() => variants[props.variant] || variants.primary)
const sizeClass = computed(() => sizes[props.size] || sizes.md)
</script>
