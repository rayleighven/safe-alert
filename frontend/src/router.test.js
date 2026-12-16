import { describe, expect, it } from 'vitest'
import { getRouteAccessDecision } from './router/index'
import { ROLES } from './services/permissions'

const authenticated = (role, overrides = {}) => ({
  isAuthenticated: true,
  mustChangePassword: false,
  user: { role },
  ...overrides,
})

describe('route role guard', () => {
  it('allows a role included in route metadata', () => {
    const target = { name: 'households', meta: { requiresAuth: true, roles: [ROLES.CHAIRPERSON] }, query: {} }

    expect(getRouteAccessDecision(target, authenticated(ROLES.CHAIRPERSON))).toBeNull()
  })

  it('redirects unauthorized roles to the dashboard', () => {
    const target = { name: 'accounts', meta: { requiresAuth: true, roles: [ROLES.SECRETARY] }, query: {} }

    expect(getRouteAccessDecision(target, authenticated(ROLES.KAGAWAD))).toEqual({ name: 'dashboard' })
  })

  it('requires authentication before checking route roles', () => {
    const target = { name: 'accounts', meta: { requiresAuth: true, roles: [ROLES.SECRETARY] }, query: {} }
    const signedOut = { isAuthenticated: false, mustChangePassword: false, user: null }

    expect(getRouteAccessDecision(target, signedOut)).toEqual({ name: 'login' })
  })

  it('keeps the forced password change gate ahead of role checks', () => {
    const target = { name: 'accounts', meta: { requiresAuth: true, roles: [ROLES.SECRETARY] }, query: {} }

    expect(getRouteAccessDecision(target, authenticated(ROLES.SECRETARY, { mustChangePassword: true })))
      .toEqual({ name: 'force-password-change' })
  })
})
