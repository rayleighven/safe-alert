import { defineStore } from 'pinia'

/**
 * One app-level confirmation dialog. Views await `ask()` and receive a
 * boolean, so the UI stays consistent and no browser `confirm()` is needed.
 */
export const useConfirmStore = defineStore('confirm', {
  state: () => ({
    open: false,
    title: '',
    message: '',
    confirmLabel: 'Continue',
    confirmVariant: 'danger',
    titleId: 'app-confirmation-dialog',
    resolver: null,
  }),

  actions: {
    ask({
      title,
      message,
      confirmLabel = 'Continue',
      confirmVariant = 'danger',
      titleId = 'app-confirmation-dialog',
    }) {
      // A second request replaces the first; the first resolves false so no
      // caller is left waiting forever.
      if (this.resolver) {
        this.resolver(false)
      }
      this.title = title
      this.message = message
      this.confirmLabel = confirmLabel
      this.confirmVariant = confirmVariant
      this.titleId = titleId
      this.open = true
      return new Promise((resolve) => {
        this.resolver = resolve
      })
    },

    respond(confirmed) {
      const resolver = this.resolver
      this.resolver = null
      this.open = false
      if (resolver) resolver(confirmed)
    },
  },
})
