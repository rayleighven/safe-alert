<template>
  <div>
    <select
      v-model="selected"
      :required="required"
      class="h-12 w-full rounded-md border border-line-strong bg-surface px-3.5 text-base text-ink transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)]"
      @change="onChange"
    >
      <option value="" disabled>Select relationship</option>
      <option v-for="option in allOptions" :key="option" :value="option">{{ option }}</option>
      <option :value="ADD_NEW">＋ Other (add a new option)…</option>
    </select>

    <div v-if="isAdding" class="mt-2 flex flex-wrap items-center gap-2">
      <input
        v-model="draft"
        type="text"
        placeholder="e.g. Grandaunt"
        class="h-12 min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-3.5 text-base text-ink transition-colors placeholder:text-ink-faint focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)]"
        @keydown.enter.prevent="addRelationship"
      />
      <button
        type="button"
        class="min-h-10 rounded-md border border-line-strong bg-surface px-3 text-sm font-semibold text-ink-secondary transition-colors hover:bg-sunken"
        @click="addRelationship"
      >
        Add to list
      </button>
      <button
        type="button"
        class="min-h-10 rounded-md px-2 text-sm font-semibold text-ink-muted transition-colors hover:bg-sunken"
        @click="cancelAdd"
      >
        Cancel
      </button>
    </div>
    <p v-if="isAdding" class="mt-1.5 text-sm text-ink-muted">
      The new option is added to this list and selected for this member.
    </p>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { RELATIONSHIP_OPTIONS } from '@/services/relationships'

const props = defineProps({
  modelValue: { type: String, default: '' },
  // Callers may narrow the list; a stored value missing from it is still shown.
  options: { type: Array, default: () => RELATIONSHIP_OPTIONS },
  required: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue'])

const ADD_NEW = '__add_new_relationship__'
const extraOptions = ref([])
const isAdding = ref(false)
const draft = ref('')
const selected = ref('')

watch(
  () => props.modelValue,
  (value) => {
    selected.value = value || ''
    // A relationship typed for an existing member must stay visible/selected.
    if (value && !props.options.includes(value) && !extraOptions.value.includes(value)) {
      extraOptions.value = [...extraOptions.value, value]
    }
  },
  { immediate: true },
)

const allOptions = computed(() => [...new Set([...props.options, ...extraOptions.value])])

function onChange(event) {
  const value = event.target.value
  if (value === ADD_NEW) {
    // Keep the previous selection until the new one is confirmed.
    isAdding.value = true
    selected.value = props.modelValue || ''
    return
  }
  emit('update:modelValue', value)
}

function addRelationship() {
  const value = (draft.value || '').trim()
  if (!value) return
  if (!allOptions.value.includes(value)) extraOptions.value = [...extraOptions.value, value]
  selected.value = value
  draft.value = ''
  isAdding.value = false
  emit('update:modelValue', value)
}

function cancelAdd() {
  isAdding.value = false
  draft.value = ''
  selected.value = props.modelValue || ''
}
</script>
