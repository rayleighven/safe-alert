/**
 * A single browser event that every part of the app can listen for when the
 * current session ends (expired, revoked, or timed out). Keeping navigation
 * out of the axios layer avoids an import cycle with the router and makes the
 * "why" available to the shell that performs the redirect.
 */
export const SESSION_ENDED_EVENT = 'safe-alert:session-ended'

export function emitSessionEnded(reason = 'expired') {
  if (typeof window === 'undefined' || typeof window.dispatchEvent !== 'function') {
    return
  }
  window.dispatchEvent(new CustomEvent(SESSION_ENDED_EVENT, { detail: { reason } }))
}
