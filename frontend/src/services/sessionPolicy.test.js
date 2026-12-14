import { describe, expect, it } from 'vitest'
import {
  SESSION_IDLE_TIMEOUT_MS,
  isIdleExpired,
  remainingIdleMs,
} from './sessionPolicy'

const NOW = 1_800_000_000_000

describe('sessionPolicy', () => {
  it('uses a 15-minute inactivity window (the access-token lifetime)', () => {
    expect(SESSION_IDLE_TIMEOUT_MS).toBe(15 * 60 * 1000)
  })

  it('does not expire inside the window', () => {
    expect(isIdleExpired(NOW - SESSION_IDLE_TIMEOUT_MS + 1, NOW)).toBe(false)
    expect(remainingIdleMs(NOW - SESSION_IDLE_TIMEOUT_MS + 1, NOW)).toBe(1)
  })

  it('expires exactly at the boundary and afterwards', () => {
    expect(isIdleExpired(NOW - SESSION_IDLE_TIMEOUT_MS, NOW)).toBe(true)
    expect(isIdleExpired(NOW - SESSION_IDLE_TIMEOUT_MS - 1, NOW)).toBe(true)
    expect(remainingIdleMs(NOW - SESSION_IDLE_TIMEOUT_MS - 1, NOW)).toBe(0)
  })

  it('treats a missing activity timestamp as not expired', () => {
    expect(isIdleExpired(null, NOW)).toBe(false)
    expect(isIdleExpired(undefined, NOW)).toBe(false)
    expect(remainingIdleMs(null, NOW)).toBe(SESSION_IDLE_TIMEOUT_MS)
  })
})
