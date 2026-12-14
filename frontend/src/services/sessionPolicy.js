/**
 * Session policy that is intentionally separate from the auth store so it can
 * be unit tested without a browser.
 *
 * The inactivity window is the same 15-minute value as the backend access
 * token (SIMPLE_JWT.ACCESS_TOKEN_LIFETIME); SAFE-ALERT has no separate idle
 * setting. The refresh token's absolute 7-day lifetime is enforced by the
 * backend and must never be extended by activity or by a background refresh.
 */
export const SESSION_IDLE_TIMEOUT_MS = 15 * 60 * 1000

export function isIdleExpired(lastActivityAt, now = Date.now(), timeoutMs = SESSION_IDLE_TIMEOUT_MS) {
  if (!Number.isFinite(lastActivityAt)) {
    return false
  }
  return now - lastActivityAt >= timeoutMs
}

export function remainingIdleMs(lastActivityAt, now = Date.now(), timeoutMs = SESSION_IDLE_TIMEOUT_MS) {
  if (!Number.isFinite(lastActivityAt)) {
    return timeoutMs
  }
  return Math.max(0, timeoutMs - (now - lastActivityAt))
}
