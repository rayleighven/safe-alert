<template>
  <div class="min-w-0">
    <span v-if="label" :class="labelBase" :id="labelId">
      {{ label }}<span v-if="required" class="ml-0.5 text-danger" aria-hidden="true">*</span>
    </span>
    <div :class="label ? 'mt-1.5' : ''" :role="groupRole" :aria-labelledby="label ? labelId : undefined">
      <slot />
    </div>
    <p v-if="hint" :class="hintBase">{{ hint }}</p>
  </div>
</template>

<script setup>
import { computed, useId } from 'vue'
import { labelBase, hintBase } from './fieldStyles'

const props = defineProps({
  label: { type: String, default: '' },
  hint: { type: String, default: '' },
  required: { type: Boolean, default: false },
  /** group | radiogroup | none */
  groupRole: { type: String, default: 'group' },
})

const uid = useId()
const labelId = computed(() => `group-label-${uid}`)
</script>
