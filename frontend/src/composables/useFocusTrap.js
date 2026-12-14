import { onBeforeUnmount, watch } from 'vue'

const FOCUSABLE = [
  'a[href]',
  'area[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ')

/**
 * Keyboard containment for dialogs and drawers.
 *
 * - Moves focus into the container when it opens (honouring data-autofocus).
 * - Cycles Tab / Shift+Tab inside it.
 * - Closes on Escape through `onEscape`.
 * - Locks page scroll and returns focus to the trigger on close.
 */
export function useFocusTrap(containerRef, isActive, options = {}) {
  const { onEscape = null, returnFocus = true } = options

  let previouslyFocused = null
  let previousOverflow = ''
  let attached = false

  function focusableNodes() {
    const container = containerRef.value
    if (!container) return []
    return Array.from(container.querySelectorAll(FOCUSABLE)).filter(
      (node) => node.offsetParent !== null || node === document.activeElement,
    )
  }

  function handleKeydown(event) {
    if (event.key === 'Escape' && onEscape) {
      event.stopPropagation()
      onEscape()
      return
    }
    if (event.key !== 'Tab') return

    const nodes = focusableNodes()
    if (nodes.length === 0) {
      event.preventDefault()
      containerRef.value?.focus()
      return
    }

    const first = nodes[0]
    const last = nodes[nodes.length - 1]
    const active = document.activeElement

    if (active === containerRef.value) {
      event.preventDefault()
      ;(event.shiftKey ? last : first).focus()
      return
    }
    if (event.shiftKey && active === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && active === last) {
      event.preventDefault()
      first.focus()
    }
  }

  function activate() {
    if (attached) return
    attached = true
    previouslyFocused = document.activeElement
    previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    document.addEventListener('keydown', handleKeydown, true)

    // Wait for the container to be visible before measuring what is focusable.
    window.requestAnimationFrame(() => {
      const container = containerRef.value
      if (!container) return
      const nodes = focusableNodes()
      const target = nodes.find((node) => node.dataset.autofocus !== undefined) || nodes[0]
      ;(target || container).focus()
    })
  }

  function deactivate() {
    if (!attached) return
    attached = false
    document.removeEventListener('keydown', handleKeydown, true)
    document.body.style.overflow = previousOverflow
    if (returnFocus && previouslyFocused && typeof previouslyFocused.focus === 'function') {
      previouslyFocused.focus()
    }
  }

  watch(isActive, (value) => (value ? activate() : deactivate()), { immediate: true })
  onBeforeUnmount(deactivate)

  return { deactivate }
}
