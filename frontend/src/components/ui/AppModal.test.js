import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AppModal from './AppModal.vue'

describe('AppModal accessibility', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('focuses the dialog when opened and restores focus to its trigger when closed', async () => {
    vi.stubGlobal('requestAnimationFrame', (callback) => window.setTimeout(callback, 0))
    const trigger = document.createElement('button')
    document.body.append(trigger)
    trigger.focus()

    const wrapper = mount(AppModal, {
      attachTo: document.body,
      props: { title: 'Map preview' },
      slots: { default: '<button type="button">Map action</button>' },
    })

    await new Promise((resolve) => window.setTimeout(resolve, 5))
    const dialog = document.querySelector('[role="dialog"]')
    expect(dialog.getAttribute('aria-labelledby')).toBeTruthy()
    expect(document.activeElement).toBe(dialog)

    wrapper.unmount()
    expect(document.activeElement).toBe(trigger)
    trigger.remove()
  })

  it('contains Tab focus and emits close on Escape', async () => {
    vi.stubGlobal('requestAnimationFrame', (callback) => window.setTimeout(callback, 0))
    const wrapper = mount(AppModal, {
      attachTo: document.body,
      props: { title: 'Keyboard test' },
      slots: { default: '<button type="button">First action</button><button type="button">Last action</button>' },
    })

    await new Promise((resolve) => window.setTimeout(resolve, 5))
    const dialog = document.querySelector('[role="dialog"]')
    const close = dialog.querySelector('button[aria-label="Close dialog"]')
    const actions = dialog.querySelectorAll('.overflow-y-auto button')
    const firstAction = actions[0]
    const lastAction = actions[1]

    // jsdom has no layout, so mark the controls as visible to useFocusTrap.
    for (const node of [close, firstAction, lastAction]) {
      Object.defineProperty(node, 'offsetParent', { configurable: true, get: () => document.body })
    }

    lastAction.focus()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }))
    expect(document.activeElement).toBe(close)

    close.focus()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }))
    expect(document.activeElement).toBe(lastAction)

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    expect(wrapper.emitted('close')).toHaveLength(1)

    wrapper.unmount()
  })
})
