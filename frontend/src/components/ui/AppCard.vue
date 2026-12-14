<template>
  <component :is="as" :class="[baseClass, paddingClass, interactiveClass]">
    <slot />
  </component>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  /** article | section | div | li */
  as: { type: String, default: 'section' },
  /** none | sm | md | lg */
  padding: { type: String, default: 'md' },
  /** Adds hover elevation; use for cards that link somewhere. */
  interactive: { type: Boolean, default: false },
  /** Removes the hairline border (for flush content areas). */
  borderless: { type: Boolean, default: false },
})

const baseClass = 'rounded-lg bg-surface'

const paddingClass = computed(() => ({
  none: '',
  sm: 'p-4',
  md: 'p-5',
  lg: 'p-5 sm:p-7',
}[props.padding] ?? 'p-5'))

const interactiveClass = computed(() => {
  const parts = []
  if (!props.borderless) parts.push('border border-line')
  if (props.interactive) {
    parts.push('transition-[box-shadow,border-color,transform] duration-150 ease-out hover:border-line-strong hover:shadow-card-hover')
  }
  return parts.join(' ')
})
</script>
