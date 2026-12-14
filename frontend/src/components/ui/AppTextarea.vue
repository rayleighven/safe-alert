<template>
  <div class="min-w-0">
    <label v-if="label" :for="fieldId" :class="labelBase">
      {{ label }}<span v-if="required" class="ml-0.5 text-danger" aria-hidden="true">*</span>
      <span v-if="required" class="sr-only">(required)</span>
    </label>

    <textarea
      :id="fieldId"
      :value="modelValue"
      :rows="rows"
      :placeholder="placeholder"
      :required="required"
      :disabled="disabled"
      :aria-invalid="error ? 'true' : undefined"
      :aria-describedby="describedBy"
      v-bind="$attrs"
      :class="[controlBase, 'mt-1.5 min-h-[6rem] resize-y py-3 leading-relaxed']"
      @input="$emit('update:modelValue', $event.target.value)"
    />

    <p v-if="error" :id="errorId" :class="errorBase" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="hintId" :class="hintBase">{{ hint }}</p>
  </div>
</template>

<script setup>
import { computed, useId } from 'vue'
import { controlBase, labelBase, hintBase, errorBase } from './fieldStyles'

defineOptions({ inheritAttrs: false })

const props = defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, default: '' },
  hint: { type: String, default: '' },
  error: { type: String, default: '' },
  placeholder: { type: String, default: '' },
  rows: { type: [String, Number], default: 3 },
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
