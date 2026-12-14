<template>
  <div class="min-w-0">
    <label v-if="label" :for="fieldId" :class="labelBase">
      {{ label }}<span v-if="required" class="ml-0.5 text-danger" aria-hidden="true">*</span>
      <span v-if="required" class="sr-only">(required)</span>
    </label>

    <div :class="[label ? 'mt-1.5' : '', 'relative']">
      <select
        :id="fieldId"
        :value="modelValue"
        :required="required"
        :disabled="disabled"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        v-bind="$attrs"
        :class="[controlBase, 'h-12 appearance-none pr-10']"
        @change="$emit('update:modelValue', $event.target.value)"
      >
        <slot />
      </select>
      <svg
        class="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint"
        viewBox="0 0 20 20"
        fill="currentColor"
        aria-hidden="true"
      >
        <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 0 1 1.06.02L10 11.17l3.71-3.94a.75.75 0 1 1 1.08 1.04l-4.25 4.5a.75.75 0 0 1-1.08 0l-4.25-4.5a.75.75 0 0 1 .02-1.06Z" clip-rule="evenodd" />
      </svg>
    </div>

    <p v-if="error" :id="errorId" :class="errorBase" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="hintId" :class="hintBase">{{ hint }}</p>
  </div>
</template>

<script setup>
import { computed, useId } from 'vue'
import { controlBase, labelBase, hintBase, errorBase } from './fieldStyles'

defineOptions({ inheritAttrs: false })

const props = defineProps({
  modelValue: { type: [String, Number], default: '' },
  label: { type: String, default: '' },
  hint: { type: String, default: '' },
  error: { type: String, default: '' },
  required: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  fieldId: { type: String, default: '' },
})

defineEmits(['update:modelValue'])

const uid = useId()
const localId = computed(() => props.fieldId || `field-${uid}`)
const hintId = computed(() => `${localId.value}-hint`)
const errorId = computed(() => `${localId.value}-error`)
const describedBy = computed(() => {
  if (props.error) return errorId.value
  if (props.hint) return hintId.value
  return undefined
})
</script>
