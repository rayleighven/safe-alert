<template>
  <AppModal :title="title" :title-id="titleId" size="sm" @close="$emit('cancel')">
    <div class="flex items-start gap-4">
      <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-ochre-line bg-ochre-soft text-ochre">
        <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v4m0 4h.01M10.3 3.7 2.9 16.5A2 2 0 0 0 4.6 19.5h14.8a2 2 0 0 0 1.7-3L13.7 3.7a2 2 0 0 0-3.4 0Z" />
        </svg>
      </span>
      <p class="text-base leading-relaxed text-ink-secondary">{{ message }}</p>
    </div>

    <template #footer>
      <AppButton variant="secondary" data-autofocus @click="$emit('cancel')">Cancel</AppButton>
      <AppButton :variant="confirmVariant" @click="$emit('confirm')">
        {{ confirmLabel }}
      </AppButton>
    </template>
  </AppModal>
</template>

<script setup>
import AppModal from './ui/AppModal.vue'
import AppButton from './ui/AppButton.vue'

defineProps({
  title: { type: String, required: true },
  message: { type: String, required: true },
  confirmLabel: { type: String, default: 'Continue' },
  /** primary | danger | ochre */
  confirmVariant: { type: String, default: 'danger' },
  titleId: { type: String, default: 'confirmation-dialog-title' },
})

defineEmits(['confirm', 'cancel'])
</script>
