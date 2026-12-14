import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/services/authApi', () => ({
  login: vi.fn(),
  refreshToken: vi.fn(),
  logout: vi.fn(),
  getProfile: vi.fn(),
}))

import * as authApi from '@/services/authApi'
import { AUTH_STORAGE_KEYS, useAuthStore } from './auth'

describe('auth store — refresh-token rotation', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('persists the rotated refresh token returned by the server', async () => {
    const store = useAuthStore()
    store.setSession('old-access', 'old-refresh', { username: 'secretary' })
    authApi.refreshToken.mockResolvedValue({
      data: { access: 'new-access', refresh: 'new-refresh' },
    })

    await expect(store.refreshAccessToken()).resolves.toBe('new-access')

    expect(store.accessToken).toBe('new-access')
    expect(store.refreshTokenValue).toBe('new-refresh')
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.access)).toBe('new-access')
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.refresh)).toBe('new-refresh')
    expect(authApi.refreshToken).toHaveBeenCalledWith('old-refresh')
  })

  it('keeps the existing refresh token when the server did not rotate it', async () => {
    const store = useAuthStore()
    store.setSession('old-access', 'old-refresh', { username: 'secretary' })
    authApi.refreshToken.mockResolvedValue({ data: { access: 'new-access' } })

    await store.refreshAccessToken()

    expect(store.refreshTokenValue).toBe('old-refresh')
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.refresh)).toBe('old-refresh')
  })

  it('does not treat a background refresh as user activity', async () => {
    const store = useAuthStore()
    store.setSession('old-access', 'old-refresh', { username: 'secretary' })
    localStorage.setItem(AUTH_STORAGE_KEYS.lastActivity, '111')
    authApi.refreshToken.mockResolvedValue({
      data: { access: 'new-access', refresh: 'new-refresh' },
    })

    await store.refreshAccessToken()

    expect(store.getLastActivityAt()).toBe(111)
  })

  it('clears tokens, user and activity state when the session expires', () => {
    const store = useAuthStore()
    store.setSession('access', 'refresh', { username: 'secretary' })

    store.expireSession('expired')

    expect(store.isAuthenticated).toBe(false)
    expect(store.user).toBeNull()
    expect(store.refreshTokenValue).toBeNull()
    expect(store.sessionEndedReason).toBe('expired')
    for (const key of Object.values(AUTH_STORAGE_KEYS)) {
      expect(localStorage.getItem(key)).toBeNull()
    }
  })

  it('clears local state even when the logout API call fails', async () => {
    const store = useAuthStore()
    store.setSession('access', 'refresh', { username: 'secretary' })
    authApi.logout.mockRejectedValue(new Error('network down'))

    await store.logout()

    expect(authApi.logout).toHaveBeenCalledWith('refresh')
    expect(store.isAuthenticated).toBe(false)
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.access)).toBeNull()
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.refresh)).toBeNull()
    expect(localStorage.getItem(AUTH_STORAGE_KEYS.user)).toBeNull()
  })

  it('adopts the rotated token pair written by another tab', () => {
    const store = useAuthStore()
    store.setSession('tab-a-access', 'tab-a-refresh', { username: 'secretary' })

    // Another tab refreshed and persisted the rotated pair.
    localStorage.setItem(AUTH_STORAGE_KEYS.access, 'tab-b-access')
    localStorage.setItem(AUTH_STORAGE_KEYS.refresh, 'tab-b-refresh')

    expect(store.syncFromStorage()).toBe(true)
    expect(store.accessToken).toBe('tab-b-access')
    expect(store.refreshTokenValue).toBe('tab-b-refresh')
  })

  it('clears the session when another tab removes it', () => {
    const store = useAuthStore()
    store.setSession('access', 'refresh', { username: 'secretary' })
    for (const key of Object.values(AUTH_STORAGE_KEYS)) {
      localStorage.removeItem(key)
    }

    expect(store.syncFromStorage()).toBe(false)
    expect(store.isAuthenticated).toBe(false)
    expect(store.user).toBeNull()
  })
})
