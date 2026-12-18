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

  it('lets every barangay staff account read the disaster records', () => {
    for (const role of [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.KAGAWAD, ROLES.HEALTHWORKER, ROLES.MDRRMO]) {
      expect(getPermissions(role).canViewDisasters).toBe(true)
      expect(ROUTE_ROLES.disasterView).toContain(role)
    }
    expect(getPermissions(ROLES.RESIDENT).canViewDisasters).toBe(false)
    expect(ROUTE_ROLES.disasterView).not.toContain(ROLES.RESIDENT)
  })

  it('keeps declaring, resolving and damage-log writes with the authorized roles', () => {
    expect(getPermissions(ROLES.KAGAWAD).canDeclareDisasters).toBe(true)
    expect(getPermissions(ROLES.HEALTHWORKER).canDeclareDisasters).toBe(false)

    for (const role of [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.MDRRMO]) {
      expect(getPermissions(role).canResolveDisasters).toBe(true)
      expect(getPermissions(role).canLogDisasterImpact).toBe(true)
    }
    expect(getPermissions(ROLES.MDRRMO).canReopenDisasters).toBe(true)
    expect(getPermissions(ROLES.SECRETARY).canReopenDisasters).toBe(false)
    expect(getPermissions(ROLES.CHAIRPERSON).canReopenDisasters).toBe(false)
    expect(getPermissions(ROLES.KAGAWAD).canReopenDisasters).toBe(false)
    expect(getPermissions(ROLES.KAGAWAD).canResolveDisasters).toBe(false)
    expect(getPermissions(ROLES.KAGAWAD).canLogDisasterImpact).toBe(false)
    expect(getPermissions(ROLES.HEALTHWORKER).canLogDisasterImpact).toBe(false)

    for (const role of [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.KAGAWAD]) {
      expect(getPermissions(role).canViewSituationReports).toBe(true)
      expect(getPermissions(role).canSubmitSituationReports).toBe(true)
    }
    expect(getPermissions(ROLES.MDRRMO).canViewSituationReports).toBe(true)
    expect(getPermissions(ROLES.MDRRMO).canSubmitSituationReports).toBe(false)
    expect(getPermissions(ROLES.HEALTHWORKER).canViewSituationReports).toBe(false)
    expect(getPermissions(ROLES.RESIDENT).canViewSituationReports).toBe(false)
  })
})
