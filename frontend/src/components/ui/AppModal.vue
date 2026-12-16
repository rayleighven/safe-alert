<template>
  <Teleport to="body">
    <div
      class="sa-modal-overlay fixed inset-0 z-50 flex items-end justify-center bg-[color:var(--sa-overlay)] sm:items-center sm:p-6"
      role="presentation"
      @click.self="requestClose"
    >
      <section
        ref="panel"
        role="dialog"
        aria-modal="true"
        :aria-labelledby="resolvedTitleId"
        :aria-describedby="description ? resolvedDescriptionId : undefined"
        tabindex="-1"
        :class="[
          'sa-modal-panel flex max-h-[92vh] w-full flex-col overflow-hidden border border-line bg-surface shadow-[var(--sa-shadow-2)] outline-none',
          'rounded-t-xl sm:rounded-xl',
          sizeClass,
        ]"
      >
        <header class="flex items-start justify-between gap-4 border-b border-line px-5 py-4 sm:px-6">
          <div class="min-w-0">
            <h2 :id="resolvedTitleId" class="text-lg font-semibold leading-snug tracking-tight text-ink">{{ title }}</h2>
            <p v-if="description" :id="resolvedDescriptionId" class="mt-1 text-sm leading-relaxed text-ink-muted">{{ description }}</p>
          </div>
          <button
            v-if="closable"
            type="button"
            class="-mr-2 -mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-md text-ink-muted transition-colors hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            aria-label="Close dialog"
            @click="requestClose"
          >
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" />
            </svg>
          </button>
        </header>

        <div class="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-6">
          <slot />
        </div>

        <footer v-if="$slots.footer" class="flex flex-wrap items-center justify-end gap-3 border-t border-line bg-sunken/70 px-5 py-4 sm:px-6">
          <slot name="footer" />
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, ref, useId } from 'vue'
import { useFocusTrap } from '@/composables/useFocusTrap'

const props = defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
  /** sm | md | lg | xl */
  size: { type: String, default: 'sm' },
  closable: { type: Boolean, default: true },
  titleId: { type: String, default: '' },
})

const emit = defineEmits(['close'])

const panel = ref(null)
const uid = useId()
const resolvedTitleId = computed(() => props.titleId || `dialog-title-${uid}`)
const resolvedDescriptionId = computed(() => `dialog-description-${uid}`)

const sizes = {
  sm: 'sm:max-w-md',
  md: 'sm:max-w-xl',
  lg: 'sm:max-w-3xl',
  xl: 'sm:max-w-5xl',
}
const sizeClass = computed(() => sizes[props.size] || sizes.sm)

function requestClose() {
  if (props.closable) emit('close')
}

// Mounted means open for this component, so the trap activates immediately.
useFocusTrap(panel, () => true, { onEscape: requestClose })
</script>
