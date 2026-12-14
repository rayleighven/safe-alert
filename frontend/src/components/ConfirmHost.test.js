import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import ConfirmHost from './ConfirmHost.vue'
import { useConfirmStore } from '@/stores/confirm'

describe('ConfirmHost', () => {
  let wrapper
  let pinia

  beforeEach(() => {
    document.body.innerHTML = ''
    pinia = createPinia()
    setActivePinia(pinia)
  })

  afterEach(() => {
    wrapper?.unmount()
    document.body.innerHTML = ''
  })

  it('renders the app dialog and resolves the prompt from its buttons', async () => {
    wrapper = mount(ConfirmHost, { global: { plugins: [pinia] }, attachTo: document.body })
    const store = useConfirmStore()
    const answer = store.ask({
      title: 'Archive hazard map?',
      message: 'This hazard map reference will move to Archives.',
      confirmLabel: 'Archive',
    })
    await flushPromises()

    expect(document.body.textContent).toContain('Archive hazard map?')
    const confirmButton = [...document.body.querySelectorAll('button')]
      .find((button) => button.textContent.trim() === 'Archive')
    expect(confirmButton).toBeTruthy()

    confirmButton.click()
    await flushPromises()

    await expect(answer).resolves.toBe(true)
    expect(store.open).toBe(false)
  })
})
