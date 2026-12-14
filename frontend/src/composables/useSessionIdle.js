import { onBeforeUnmount, onMounted, watch } from 'vue'
import { AUTH_STORAGE_KEYS, useAuthStore } from '@/stores/auth'
import * as authApi from '@/services/authApi'
import { SESSION_IDLE_TIMEOUT_MS, isIdleExpired, remainingIdleMs } from '@/services/sessionPolicy'
import { emitSessionEnded } from '@/services/sessionEvents'

const ACTIVITY_WRITE_INTERVAL_MS = 10 * 1000
const RECHECK_INTERVAL_MS = 30 * 1000

/**
 * Ends the session after SESSION_IDLE_TIMEOUT_MS without genuine user input.
 *
 * Important: only real user events call `recordActivity()`. Background token
 * refreshes are deliberately excluded, so a refresh cannot extend the idle
 * window. The backend still enforces the absolute 7-day refresh lifetime.
 */
export function useSessionIdle() {
  const authStore = useAuthStore()
  let timer = null
  let lastActivityWriteAt = 0

  function clearTimer() {
    if (timer !== null) {
      window.clearTimeout(timer)
      timer = null
    }
  }

  function endIdleSession() {
    if (!authStore.isAuthenticated) {
      return
    }
    clearTimer()
    const refreshToken = authStore.refreshTokenValue
    authStore.expireSession('inactivity')
    // Best-effort server-side revocation. The logout endpoint accepts the
    // refresh token itself, so this works even after the access token expired.
    if (refreshToken) {
      authApi.logout(refreshToken).catch(() => {})
    }
    emitSessionEnded('inactivity')
  }

  function scheduleCheck() {
    clearTimer()
    if (!authStore.isAuthenticated) {
      return
    }
    const lastActivityAt = authStore.getLastActivityAt()
    if (lastActivityAt === null) {
      authStore.recordActivity()
      lastActivityWriteAt = Date.now()
      scheduleCheck()
      return
    }
    if (isIdleExpired(lastActivityAt)) {
      endIdleSession()
      return
    }
    const wait = Math.min(remainingIdleMs(lastActivityAt), RECHECK_INTERVAL_MS)
    timer = window.setTimeout(checkIdle, Math.max(wait, 1000))
  }

  function checkIdle() {
    const lastActivityAt = authStore.getLastActivityAt()
    if (lastActivityAt !== null && isIdleExpired(lastActivityAt)) {
      endIdleSession()
      return
    }
    scheduleCheck()
  }

  function markActivity() {
    if (!authStore.isAuthenticated) {
      return
    }
    const now = Date.now()
    if (now - lastActivityWriteAt >= ACTIVITY_WRITE_INTERVAL_MS) {
      authStore.recordActivity(now)
      lastActivityWriteAt = now
    }
    scheduleCheck()
  }

  function onVisibilityChange() {
    if (document.visibilityState === 'visible') {
      checkIdle()
    }
  }

  function onStorageChange(event) {
    if (!event.key || !Object.values(AUTH_STORAGE_KEYS).includes(event.key)) {
      return
    }
    const hadSession = authStore.isAuthenticated
    const stillAuthenticated = authStore.syncFromStorage()
    if (hadSession && !stillAuthenticated) {
      emitSessionEnded('logout')
      return
    }
    if (stillAuthenticated) {
      scheduleCheck()
    }
  }

  const activityEvents = ['pointerdown', 'keydown', 'touchstart', 'wheel']
  const passive = { passive: true }

  onMounted(() => {
    if (authStore.isAuthenticated && authStore.getLastActivityAt() === null) {
      authStore.recordActivity()
      lastActivityWriteAt = Date.now()
    }
    activityEvents.forEach((name) => window.addEventListener(name, markActivity, passive))
    window.addEventListener('scroll', markActivity, passive)
    document.addEventListener('visibilitychange', onVisibilityChange)
    window.addEventListener('storage', onStorageChange)
    scheduleCheck()
  })

  watch(
    () => authStore.isAuthenticated,
    (authenticated) => {
      if (authenticated) {
        authStore.recordActivity()
        lastActivityWriteAt = Date.now()
        scheduleCheck()
      } else {
        clearTimer()
      }
    },
  )

  onBeforeUnmount(() => {
    clearTimer()
    activityEvents.forEach((name) => window.removeEventListener(name, markActivity, passive))
    window.removeEventListener('scroll', markActivity, passive)
    document.removeEventListener('visibilitychange', onVisibilityChange)
    window.removeEventListener('storage', onStorageChange)
  })
}

export { SESSION_IDLE_TIMEOUT_MS }
