import { useConfirmStore } from '@/stores/confirm'

export function confirmAction(options) {
  return useConfirmStore().ask(options)
}
