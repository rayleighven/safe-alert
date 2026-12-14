import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { useConfirmStore } from './confirm'

describe('confirm store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('opens a dialog and resolves true only when confirmed', async () => {
    const store = useConfirmStore()
    const answer = store.ask({
      title: 'Archive hazard map?',
      message: 'It will move to Archives.',
      confirmLabel: 'Archive',
    })

    expect(store.open).toBe(true)
    expect(store.title).toBe('Archive hazard map?')
    expect(store.confirmLabel).toBe('Archive')

    store.respond(true)

    await expect(answer).resolves.toBe(true)
    expect(store.open).toBe(false)
  })

  it('resolves false when cancelled', async () => {
    const store = useConfirmStore()
    const answer = store.ask({ title: 'Restore record?', message: 'Restore it.' })

    store.respond(false)

    await expect(answer).resolves.toBe(false)
  })

  it('resolves a superseded request false instead of leaving it pending', async () => {
    const store = useConfirmStore()
    const first = store.ask({ title: 'First', message: 'First action' })
    const second = store.ask({ title: 'Second', message: 'Second action' })

    await expect(first).resolves.toBe(false)
    store.respond(true)
    await expect(second).resolves.toBe(true)
  })
})
