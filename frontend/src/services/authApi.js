import api from './api'

export function login(username, password, accessArea = null) {
  return api.post('/auth/login/', { username, password, ...(accessArea ? { access_area: accessArea } : {}) })
}

export function refreshToken(refresh) {
  return api.post('/auth/login/refresh/', { refresh })
}

export function logout(refresh) {
  return api.post('/auth/logout/', { refresh })
}

export function requestPasswordReset(email) {
  return api.post('/auth/password-reset/request/', { email })
}

export function confirmPasswordReset(email, otp, newPassword, confirmPassword) {
  return api.post('/auth/password-reset/confirm/', {
    email,
    otp,
    new_password: newPassword,
    confirm_password: confirmPassword,
  })
}

export function getProfile() {
  return api.get('/auth/profile/')
}

export function updateProfile(data) {
  return api.patch('/auth/profile/', data)
}

export function changePassword(currentPassword, newPassword, confirmPassword) {
  return api.post('/auth/profile/change-password/', {
    current_password: currentPassword,
    new_password: newPassword,
    confirm_password: confirmPassword,
  })
}

export function createResidentAccount(data) {
  return api.post('/auth/users/create-resident/', data)
}

// Paginated/filtered when params are passed (page, page_size, search, purok,
// status, role_group); callers that pass nothing keep the plain list.
export function listBarangayAccounts(params) {
  return params ? api.get('/auth/users/', { params }) : api.get('/auth/users/')
}

// Tab counts for the Accounts page, narrowed by the current search/purok/status.
export function listAccountRoleCounts(params) {
  return params ? api.get('/auth/users/role-counts/', { params }) : api.get('/auth/users/role-counts/')
}

export function createBarangayAccount(data) {
  return api.post('/auth/users/', data)
}

export function updateBarangayAccount(userId, data) {
  return api.patch(`/auth/users/${userId}/`, data)
}

// Audit trail (Barangay Secretary only). Paginated server-side, 50 per page.
export function listAuditLogs(params) {
  return params ? api.get('/auth/audit-logs/', { params }) : api.get('/auth/audit-logs/')
}
