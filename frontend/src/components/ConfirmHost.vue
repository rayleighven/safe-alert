<template>
  <ConfirmActionDialog
    v-if="confirm.open"
    :title="confirm.title"
    :message="confirm.message"
    :confirm-label="confirm.confirmLabel"
    :confirm-variant="confirm.confirmVariant"
    :title-id="confirm.titleId"
    @confirm="confirm.respond(true)"
    @cancel="confirm.respond(false)"
  />
</template>

<script setup>
import { useConfirmStore } from '@/stores/confirm'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'

const confirm = useConfirmStore()
</script>
