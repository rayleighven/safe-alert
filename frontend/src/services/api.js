import axios from 'axios'
import { useAuthStore } from '@/stores/auth'
import { emitSessionEnded } from '@/services/sessionEvents'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  // A request that cannot reach the server must fail visibly instead of
  // leaving a page in a permanent loading state.
  timeout: 20_000,
})

/**
 * Read rows from either a plain-array response (custom actions) or the
 * project-wide DRF pagination envelope `{count, next, previous, results}`.
 * Keeping this in one place makes every list view safe after pagination became
 * the default.
 */
export function listResults(response) {
  const data = response?.data
  if (Array.isArray(data)) return data
  return Array.isArray(data?.results) ? data.results : []
}

export function listCount(response) {
  const data = response?.data
  if (Array.isArray(data)) return data.length
  return Number.isFinite(data?.count) ? data.count : 0
}

api.interceptors.request.use((config) => {
  const authStore = useAuthStore()
  if (authStore.accessToken) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${authStore.accessToken}`
  }
  return config
})

let isRefreshing = false
let refreshSubscribers = []

function subscribeTokenRefresh(resolve, reject) {
  refreshSubscribers.push({ resolve, reject })
}

function onTokenRefreshed(newToken) {
  refreshSubscribers.forEach(({ resolve }) => resolve(newToken))
  refreshSubscribers = []
}

function onTokenRefreshFailed(error) {
  refreshSubscribers.forEach(({ reject }) => reject(error))
  refreshSubscribers = []
}

// Requests to these endpoints must never trigger the refresh-retry flow.
// `/auth/login/refresh/` returning 401 means the refresh token itself is
// invalid; `/auth/logout/` must not silently refresh a session that is being
// ended; `/auth/login/` 401 means bad credentials.
const AUTH_ENDPOINTS = ['/auth/login/', '/auth/login/refresh/', '/auth/logout/']

function isAuthEndpoint(url) {
  return AUTH_ENDPOINTS.some((endpoint) => url && url.includes(endpoint))
}

function endSession(reason) {
  const authStore = useAuthStore()
  const hadSession = authStore.isAuthenticated
  authStore.expireSession(reason)
  // Emit once: after the store is cleared, later 401s are already anonymous.
  if (hadSession) {
    emitSessionEnded(reason)
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const authStore = useAuthStore()
    const originalRequest = error.config

    if (!originalRequest || !error.response || error.response.status !== 401) {
      return Promise.reject(error)
    }

    // A retried request that is still 401 means the newly issued access token
    // was rejected as well (e.g. the account was deactivated mid-request).
    // Do not refresh again: that is the loop this guard exists to prevent.
    if (originalRequest._retry) {
      endSession('expired')
      return Promise.reject(error)
    }

    if (isAuthEndpoint(originalRequest.url)) {
      return Promise.reject(error)
    }

    if (!authStore.refreshTokenValue) {
      endSession('expired')
      return Promise.reject(error)
    }

    if (isRefreshing) {
      // While one refresh is in flight, queue the other failing requests and
      // retry them exactly once with the same new access token.
      return new Promise((resolve, reject) => {
        subscribeTokenRefresh((newToken) => {
          originalRequest.headers = originalRequest.headers || {}
          originalRequest.headers.Authorization = `Bearer ${newToken}`
          resolve(api(originalRequest))
        }, reject)
      })
    }

    originalRequest._retry = true
    isRefreshing = true

    try {
      const newToken = await authStore.refreshAccessToken()
      // Release the lock before notifying waiters: a request that arrives
      // after this point must start a new refresh rather than queue forever.
      isRefreshing = false
      onTokenRefreshed(newToken)
      originalRequest.headers = originalRequest.headers || {}
      originalRequest.headers.Authorization = `Bearer ${newToken}`
      return api(originalRequest)
    } catch (refreshError) {
      isRefreshing = false
      onTokenRefreshFailed(refreshError)
      endSession('expired')
      return Promise.reject(refreshError)
    }
  },
)

export default api
