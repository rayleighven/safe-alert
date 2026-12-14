import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useSessionIdle } from './useSessionIdle'
import { SESSION_IDLE_TIMEOUT_MS } from '@/services/sessionPolicy'
import { SESSION_ENDED_EVENT } from '@/services/sessionEvents'
import { AUTH_STORAGE_KEYS, useAuthStore } from '@/stores/auth'

vi.mock('@/services/authApi', () => ({
  login: vi.fn(),
  refreshToken: vi.fn(),
  logout: vi.fn().mockResolvedValue({ data: {} }),
  getProfile: vi.fn(),
}))

const Host = defineComponent({
  setup() {
    useSessionIdle()
    return () => h('div')
  },
})

describe('useSessionIdle — automatic logout', () => {
  let wrapper
  let sessionEndedListener

  beforeEach(() => {
    localStorage.clear()
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-07T12:00:00Z'))
    sessionEndedListener = vi.fn()
    window.addEventListener(SESSION_ENDED_EVENT, sessionEndedListener)
  })

  afterEach(() => {
    wrapper?.unmount()
    window.removeEventListener(SESSION_ENDED_EVENT, sessionEndedListener)
    vi.useRealTimers()
    localStorage.clear()
  })

  function mountAuthenticated(activityAgeMs = 0) {
    const pinia = createPinia()
    setActivePinia(pinia)
    const store = useAuthStore()
    store.setSession('access-token', 'refresh-token', { username: 'secretary' })
    localStorage.setItem(AUTH_STORAGE_KEYS.lastActivity, String(Date.now() - activityAgeMs))
    wrapper = mount(Host, { global: { plugins: [pinia] } })
    return store
  }

  it('logs out immediately when the inactivity window already elapsed', () => {
    const store = mountAuthenticated(SESSION_IDLE_TIMEOUT_MS + 1000)

    expect(store.isAuthenticated).toBe(false)
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.access)).toBeNull()
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.refresh)).toBeNull()
    expect(sessionEndedListener).toHaveBeenCalledTimes(1)
    expect(sessionEndedListener.mock.calls[0][0].detail.reason).toBe('inactivity')
  })

  it('keeps an active session alive before the inactivity timeout', () => {
    const store = mountAuthenticated()

    vi.advanceTimersByTime(14 * 60 * 1000)

    expect(store.isAuthenticated).toBe(true)
    expect(sessionEndedListener).not.toHaveBeenCalled()
  })

  it('logs out after 15 minutes without user input', () => {
    const store = mountAuthenticated()

    vi.advanceTimersByTime(SESSION_IDLE_TIMEOUT_MS + 1000)

    expect(store.isAuthenticated).toBe(false)
    expect(sessionEndedListener).toHaveBeenCalled()
  })

  it('resets the idle window only on genuine user activity', () => {
    const store = mountAuthenticated()

    vi.advanceTimersByTime(10 * 60 * 1000)
    window.dispatchEvent(new Event('keydown'))
    vi.advanceTimersByTime(10 * 60 * 1000)

    // 10 minutes after the last real input, so the session is still valid.
    expect(store.isAuthenticated).toBe(true)

    vi.advanceTimersByTime(5 * 60 * 1000 + 1000)
    expect(store.isAuthenticated).toBe(false)
  })
})
