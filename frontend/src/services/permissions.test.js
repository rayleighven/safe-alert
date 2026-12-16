import { describe, expect, it } from 'vitest'
import { getPermissions, ROLES, ROUTE_ROLES } from './permissions'

describe('frontend role capabilities', () => {
  it('allows the chairperson household view on desktop and mobile navigation', () => {
    const permissions = getPermissions({ role: ROLES.CHAIRPERSON })

    expect(permissions.canViewHouseholds).toBe(true)
    expect(permissions.canViewStaffHouseholds).toBe(true)
  })

  it('keeps healthworker SMS access hidden pending business policy alignment', () => {
    const permissions = getPermissions({ role: ROLES.HEALTHWORKER })

    expect(permissions.canViewSms).toBe(false)
    expect(permissions.canSendSms).toBe(false)
    expect(ROUTE_ROLES.smsView).not.toContain(ROLES.HEALTHWORKER)
  })

  it('keeps MDRRMO SMS read-only in the frontend', () => {
    const permissions = getPermissions(ROLES.MDRRMO)

    expect(permissions.canViewSms).toBe(true)
    expect(permissions.canSendSms).toBe(false)
  })

  it('restricts account administration and archives to the secretary', () => {
    expect(getPermissions(ROLES.SECRETARY).canManageAccounts).toBe(true)
    expect(getPermissions(ROLES.CHAIRPERSON).canManageAccounts).toBe(false)
    expect(getPermissions(ROLES.MDRRMO).canViewArchives).toBe(false)
  })
})
