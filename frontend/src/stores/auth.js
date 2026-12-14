import { defineStore } from 'pinia'
import * as authApi from '@/services/authApi'

export const AUTH_STORAGE_KEYS = Object.freeze({
  access: 'safe_alert_access_token',
  refresh: 'safe_alert_refresh_token',
  user: 'safe_alert_user',
  lastActivity: 'safe_alert_last_activity_at',
})

function readStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(AUTH_STORAGE_KEYS.user) || 'null')
  } catch {
    // A corrupt entry must not stop the app from booting.
    localStorage.removeItem(AUTH_STORAGE_KEYS.user)
    return null
  }
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    accessToken: localStorage.getItem(AUTH_STORAGE_KEYS.access) || null,
    refreshTokenValue: localStorage.getItem(AUTH_STORAGE_KEYS.refresh) || null,
    user: readStoredUser(),
    // Why the last session ended: 'expired' | 'inactivity' | 'logout' | null.
    // Kept in memory only; it is safe for the login screen to ignore it.
    sessionEndedReason: null,
  }),

  getters: {
    isAuthenticated: (state) => !!state.accessToken,
    role: (state) => (state.user ? state.user.role : null),
    mustChangePassword: (state) => !!state.user?.must_change_password,
  },

  actions: {
    async login(username, password, accessArea = null) {
      const response = await authApi.login(username, password, accessArea)
      this.setSession(response.data.access, response.data.refresh, response.data.user)
      return response.data.user
    },

    setSession(accessToken, refreshTokenValue, user) {
      if (!accessToken) {
        throw new Error('The server did not return an access token.')
      }
      this.accessToken = accessToken
      this.refreshTokenValue = refreshTokenValue || null
      this.user = user || null
      this.sessionEndedReason = null

      localStorage.setItem(AUTH_STORAGE_KEYS.access, accessToken)
      if (this.refreshTokenValue) {
        localStorage.setItem(AUTH_STORAGE_KEYS.refresh, this.refreshTokenValue)
      } else {
        localStorage.removeItem(AUTH_STORAGE_KEYS.refresh)
      }
      if (this.user) {
        localStorage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(this.user))
      } else {
        localStorage.removeItem(AUTH_STORAGE_KEYS.user)
      }
      this.recordActivity()
    },

    /**
     * Exchange the refresh token for a new access token.
     *
     * The backend rotates refresh tokens (and blacklists the old one), so the
     * rotated token MUST be persisted here. Failing to do so makes the next
     * silent refresh send a blacklisted token and forces an unexpected logout.
     */
    async refreshAccessToken() {
      if (!this.refreshTokenValue) {
        throw new Error('No refresh token available.')
      }

      const response = await authApi.refreshToken(this.refreshTokenValue)
      const accessToken = response?.data?.access
      if (!accessToken) {
        throw new Error('The server did not return an access token.')
      }

      this.accessToken = accessToken
      localStorage.setItem(AUTH_STORAGE_KEYS.access, accessToken)

      // Rotation can be disabled server-side; only replace the stored refresh
      // token when the server actually issued a new one.
      const rotatedRefreshToken = response?.data?.refresh
      if (rotatedRefreshToken) {
        this.refreshTokenValue = rotatedRefreshToken
        localStorage.setItem(AUTH_STORAGE_KEYS.refresh, rotatedRefreshToken)
      }

      return accessToken
    },

    async fetchProfile() {
      const response = await authApi.getProfile()
      this.updateUser(response.data)
      return response.data
    },

    updateUser(patch) {
      this.user = { ...(this.user || {}), ...patch }
      localStorage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(this.user))
      return this.user
    },

    /** Record genuine user activity. Background token refresh never calls this. */
    recordActivity(at = Date.now()) {
      if (!this.isAuthenticated) {
        return
      }
      localStorage.setItem(AUTH_STORAGE_KEYS.lastActivity, String(at))
    },

    getLastActivityAt() {
      const raw = localStorage.getItem(AUTH_STORAGE_KEYS.lastActivity)
      if (!raw) {
        return null
      }
      const parsed = Number(raw)
      return Number.isFinite(parsed) && parsed > 0 ? parsed : null
    },

    /**
     * Re-read the session written by another tab. Refresh-token rotation means
     * a stale tab MUST adopt the newest pair, otherwise its next refresh would
     * present an already-blacklisted token and end the whole session.
     */
    syncFromStorage() {
      const accessToken = localStorage.getItem(AUTH_STORAGE_KEYS.access)
      const refreshTokenValue = localStorage.getItem(AUTH_STORAGE_KEYS.refresh)
      if (!accessToken) {
        this.clearSession()
        return false
      }
      this.accessToken = accessToken
      this.refreshTokenValue = refreshTokenValue
      this.user = readStoredUser()
      return true
    },

    /**
     * End the local session without calling the server. Used by the inactivity
     * timer and by the 401 interceptor, which have already established that the
     * session is no longer usable.
     */
    expireSession(reason = 'expired') {
      this.sessionEndedReason = reason
      this.clearSession()
    },

    async logout() {
      try {
        if (this.refreshTokenValue) {
          await authApi.logout(this.refreshTokenValue)
        }
      } catch {
        // Server-side revocation is best-effort. Local credentials are always
        // cleared below, and never logged: the error object can contain the
        // Authorization header.
      } finally {
        this.clearSession()
      }
    },

    clearSession() {
      this.accessToken = null
      this.refreshTokenValue = null
      this.user = null
      localStorage.removeItem(AUTH_STORAGE_KEYS.access)
      localStorage.removeItem(AUTH_STORAGE_KEYS.refresh)
      localStorage.removeItem(AUTH_STORAGE_KEYS.user)
      localStorage.removeItem(AUTH_STORAGE_KEYS.lastActivity)
    },
  },
})
