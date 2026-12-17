/**
 * Frontend capabilities for navigation and route-level UX guards.
 * The Django API remains the authorization authority for every request.
 */
export const ROLES = Object.freeze({
  SECRETARY: 'Barangay Secretary',
  CHAIRPERSON: 'BDRRMC Chairperson',
  KAGAWAD: 'Barangay Kagawad/Tanod',
  HEALTHWORKER: 'Barangay Healthworker',
  MDRRMO: 'MDRRMO Officer',
  RESIDENT: 'Resident',
})

export const ALL_ROLES = Object.freeze(Object.values(ROLES))

const HOUSEHOLD_VIEW_ROLES = [
  ROLES.SECRETARY,
  ROLES.CHAIRPERSON,
  ROLES.KAGAWAD,
  ROLES.HEALTHWORKER,
  ROLES.MDRRMO,
  ROLES.RESIDENT,
]
const STAFF_HOUSEHOLD_VIEW_ROLES = HOUSEHOLD_VIEW_ROLES.filter((role) => role !== ROLES.RESIDENT)
const VULNERABILITY_VIEW_ROLES = STAFF_HOUSEHOLD_VIEW_ROLES
const CENTER_VIEW_ROLES = ALL_ROLES
const MAP_VIEW_ROLES = ALL_ROLES
const ANNOUNCEMENT_VIEW_ROLES = ALL_ROLES
const REPORT_VIEW_ROLES = ALL_ROLES
const SITUATION_REPORT_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.KAGAWAD, ROLES.MDRRMO]
const SITUATION_REPORT_SUBMIT_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.KAGAWAD]
const DISASTER_MANAGEMENT_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.MDRRMO]
const SMS_VIEW_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.KAGAWAD, ROLES.MDRRMO]
const SMS_SEND_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.KAGAWAD]
const CONTENT_MANAGEMENT_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON, ROLES.MDRRMO]
const BARANGAY_CONTENT_MANAGEMENT_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON]
const CENTER_CREATE_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON]
const CENTER_EDIT_ROLES = [ROLES.SECRETARY, ROLES.CHAIRPERSON]

const includesRole = (roles, role) => roles.includes(role)

export function hasAnyRole(userOrRole, roles) {
  const role = typeof userOrRole === 'string' ? userOrRole : userOrRole?.role
  return includesRole(roles, role)
}

export function getPermissions(userOrRole) {
  const role = typeof userOrRole === 'string' ? userOrRole : userOrRole?.role
  const isSecretary = role === ROLES.SECRETARY

  return Object.freeze({
    role,
    isSecretary,
    isMDRRMO: role === ROLES.MDRRMO,
    isResident: role === ROLES.RESIDENT,
    canViewHouseholds: includesRole(HOUSEHOLD_VIEW_ROLES, role),
    canViewStaffHouseholds: includesRole(STAFF_HOUSEHOLD_VIEW_ROLES, role),
    canViewVulnerabilityDetails: includesRole(VULNERABILITY_VIEW_ROLES, role),
    canManageHouseholds: isSecretary,
    canImportHouseholds: isSecretary,
    canViewCenters: includesRole(CENTER_VIEW_ROLES, role),
    canCreateCenters: includesRole(CENTER_CREATE_ROLES, role),
    canManageCenters: includesRole(CENTER_EDIT_ROLES, role),
    canUpdateCenterOccupancy: role === ROLES.KAGAWAD,
    canViewMaps: includesRole(MAP_VIEW_ROLES, role),
    canManageMaps: includesRole(BARANGAY_CONTENT_MANAGEMENT_ROLES, role),
    canViewAnnouncements: includesRole(ANNOUNCEMENT_VIEW_ROLES, role),
    canManageAnnouncements: includesRole(CONTENT_MANAGEMENT_ROLES, role),
    canViewSms: includesRole(SMS_VIEW_ROLES, role),
    canSendSms: includesRole(SMS_SEND_ROLES, role),
    canViewReports: includesRole(REPORT_VIEW_ROLES, role),
    canViewSituationReports: includesRole(SITUATION_REPORT_ROLES, role),
    canSubmitSituationReports: includesRole(SITUATION_REPORT_SUBMIT_ROLES, role),
    canManageDisasters: includesRole(DISASTER_MANAGEMENT_ROLES, role),
    canViewArchives: isSecretary,
    canManageAccounts: isSecretary,
    canViewAuditLogs: isSecretary,
  })
}

export const ROUTE_ROLES = Object.freeze({
  authenticated: ALL_ROLES,
  secretary: [ROLES.SECRETARY],
  householdView: HOUSEHOLD_VIEW_ROLES,
  staffHouseholdView: STAFF_HOUSEHOLD_VIEW_ROLES,
  centerView: CENTER_VIEW_ROLES,
  centerCreate: CENTER_CREATE_ROLES,
  centerEdit: CENTER_EDIT_ROLES,
  announcementView: ANNOUNCEMENT_VIEW_ROLES,
  announcementManage: CONTENT_MANAGEMENT_ROLES,
  smsView: SMS_VIEW_ROLES,
  mapView: MAP_VIEW_ROLES,
  mapManage: BARANGAY_CONTENT_MANAGEMENT_ROLES,
  reportView: REPORT_VIEW_ROLES,
  situationReports: SITUATION_REPORT_ROLES,
  disasterManage: DISASTER_MANAGEMENT_ROLES,
})
