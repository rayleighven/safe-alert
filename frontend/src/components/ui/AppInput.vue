<template>
  <div class="min-w-0">
    <label v-if="label" :for="localId" :class="labelBase">
      {{ label }}<span v-if="required" class="ml-0.5 text-danger" aria-hidden="true">*</span>
      <span v-if="required" class="sr-only">(required)</span>
    </label>

    <div :class="[label ? 'mt-1.5' : '', 'relative']">
      <input
        ref="inputRef"
        :id="localId"
        :value="modelValue"
        :type="type"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :required="required"
        :readonly="readonly"
        :disabled="disabled"
        :inputmode="inputmode"
        :name="name"
        :step="step"
        :min="min"
        :max="max"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        v-bind="$attrs"
        :class="[controlBase, 'h-12', $slots.suffix ? 'pr-12' : '']"
        @input="onInput"
        @blur="$emit('blur', $event)"
      />
      <div v-if="$slots.suffix" class="absolute inset-y-0 right-1.5 flex items-center">
        <slot name="suffix" />
      </div>
    </div>

    <p v-if="error" :id="errorId" :class="errorBase" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="hintId" :class="hintBase">{{ hint }}</p>
  </div>
</template>

<script setup>
import { computed, ref, useId } from 'vue'
import { controlBase, labelBase, hintBase, errorBase } from './fieldStyles'

defineOptions({ inheritAttrs: false })

const inputRef = ref(null)
defineExpose({
  focus: () => inputRef.value?.focus(),
})

const props = defineProps({
  modelValue: { type: [String, Number], default: '' },
  label: { type: String, default: '' },
  hint: { type: String, default: '' },
  error: { type: String, default: '' },
  type: { type: String, default: 'text' },
  placeholder: { type: String, default: '' },
  autocomplete: { type: String, default: 'off' },
  inputmode: { type: String, default: undefined },
  name: { type: String, default: undefined },
  step: { type: [String, Number], default: undefined },
  min: { type: [String, Number], default: undefined },
  max: { type: [String, Number], default: undefined },
  required: { type: Boolean, default: false },
  readonly: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  /** 'number' keeps v-model.number semantics for numeric fields. */
  cast: { type: String, default: 'string' },
  fieldId: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'blur'])

const uid = useId()
const localId = computed(() => props.fieldId || `field-${uid}`)
const hintId = computed(() => `${localId.value}-hint`)
const errorId = computed(() => `${localId.value}-error`)
const describedBy = computed(() => {
  if (props.error) return errorId.value
  if (props.hint) return hintId.value
  return undefined
})

function onInput(event) {
  const raw = event.target.value
  emit('update:modelValue', props.cast === 'number' && raw !== '' ? Number(raw) : raw)
}
</script>
