import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { hasAnyRole, ROUTE_ROLES } from '@/services/permissions'

const routes = [
  { path: '/', name: 'landing', component: () => import('@/views/auth/LandingView.vue'), meta: { requiresAuth: false } },
  { path: '/sign-in', name: 'access-select', component: () => import('@/views/auth/AccessSelectionView.vue'), meta: { requiresAuth: false } },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/auth/LoginView.vue'),
    meta: { requiresAuth: false },
  },
  {
    path: '/change-password',
    name: 'force-password-change',
    component: () => import('@/views/auth/ForcePasswordChangeView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/dashboard',
    name: 'dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.authenticated },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('@/views/auth/ProfileView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.authenticated },
  },
  {
    path: '/accounts',
    name: 'accounts',
    component: () => import('@/views/auth/AccountsView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.secretary },
  },
  {
    path: '/households',
    name: 'households',
    component: () => import('@/views/households/HouseholdListView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.householdView },
  },
  {
    path: '/households/new',
    name: 'household-new',
    component: () => import('@/views/households/HouseholdFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.secretary },
  },
  {
    path: '/households/import',
    name: 'household-import',
    // Lazy-loaded: only the Barangay Secretary opens this page.
    component: () => import('@/views/households/RbiImportView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.secretary },
  },
  {
    path: '/households/:id/edit',
    name: 'household-edit',
    component: () => import('@/views/households/HouseholdFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.secretary },
  },
  {
    path: '/households/:id',
    name: 'household-detail',
    component: () => import('@/views/households/HouseholdDetailView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.householdView },
  },
  {
    path: '/evacuation-centers',
    name: 'evacuation-centers',
    component: () => import('@/views/evacuation-centers/EvacuationCenterListView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.centerView },
  },
  {
    path: '/disasters',
    name: 'disaster-management',
    component: () => import('@/views/incidents/DisasterDashboardView.vue'),
    // Every barangay staff account can read the disaster records; write actions
    // are gated inside the page (and by the API) per role.
    meta: { requiresAuth: true, roles: ROUTE_ROLES.disasterView },
  },
  {
    path: '/evacuation-centers/new',
    name: 'evacuation-center-new',
    component: () => import('@/views/evacuation-centers/EvacuationCenterFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.centerCreate },
  },
  {
    path: '/evacuation-centers/:id/edit',
    name: 'evacuation-center-edit',
    component: () => import('@/views/evacuation-centers/EvacuationCenterFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.centerEdit },
  },
  {
    path: '/evacuation-centers/:id',
    name: 'evacuation-center-detail',
    component: () => import('@/views/evacuation-centers/EvacuationCenterDetailView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.centerView },
  },
  {
    path: '/announcements',
    name: 'announcements',
    component: () => import('@/views/announcements/AnnouncementListView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.announcementView },
  },
  {
    path: '/announcements/new',
    name: 'announcement-new',
    component: () => import('@/views/announcements/AnnouncementFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.announcementManage },
  },
  {
    path: '/announcements/:id',
    name: 'announcement-detail',
    component: () => import('@/views/announcements/AnnouncementDetailView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.announcementView },
  },
  {
    path: '/announcements/:id/edit',
    name: 'announcement-edit',
    component: () => import('@/views/announcements/AnnouncementFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.announcementManage },
  },
  {
    path: '/sms-notifications',
    name: 'sms-notifications',
    component: () => import('@/views/announcements/SmsNotificationListView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.smsView },
  },
  {
    path: '/hazard-maps',
    name: 'hazard-maps',
    component: () => import('@/views/maps/HazardMapListView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.mapView },
  },
  {
    path: '/hazard-maps/new',
    name: 'hazard-map-new',
    component: () => import('@/views/maps/HazardMapFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.mapManage },
  },
  {
    path: '/hazard-maps/:id/edit',
    name: 'hazard-map-edit',
    component: () => import('@/views/maps/HazardMapFormView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.mapManage },
  },
  {
    path: '/hazard-maps/:id/preview',
    name: 'hazard-map-preview',
    // Own page (not an overlay): the map gets the full width and its own
    // zoom/pan/full-screen controls.
    component: () => import('@/views/maps/HazardMapPreviewView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.mapView },
  },
  {
    path: '/hazard-maps/noah/:hazard',
    name: 'hazard-map-noah',
    // The built-in Project NOAH dataset, opened without creating a map record.
    component: () => import('@/views/maps/HazardMapInteractiveView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.mapView },
  },
  {
    path: '/hazard-maps/:id/interactive',
    name: 'hazard-map-interactive',
    // Lazy-loaded: pulls in MapLibre GL, which is large and only needed here.
    component: () => import('@/views/maps/HazardMapInteractiveView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.mapView },
  },
  {
    path: '/reports',
    name: 'reports',
    component: () => import('@/views/reports/ReportsView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.reportView },
  },
  {
    path: '/situation-reports',
    name: 'situation-reports',
    component: () => import('@/views/incidents/SituationReportsView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.situationReports },
  },
  {
    path: '/archives',
    name: 'archives',
    component: () => import('@/views/ArchiveDashboardView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.secretary },
  },
  {
    path: '/audit-logs',
    name: 'audit-logs',
    // Secretary-only: the API also refuses every other role.
    component: () => import('@/views/auth/AuditLogView.vue'),
    meta: { requiresAuth: true, roles: ROUTE_ROLES.secretary },
  },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { requiresAuth: false, title: 'Page not found', description: 'The requested SAFE-ALERT page could not be found.' } },
]

const pageMeta = {
  landing: ['SAFE-ALERT | Community Readiness', 'SAFE-ALERT supports disaster readiness and emergency coordination in Baclayon, Bohol.'],
  'access-select': ['Choose Access | SAFE-ALERT', 'Choose the area associated with your SAFE-ALERT account.'],
  login: ['Sign In | SAFE-ALERT', 'Sign in to access SAFE-ALERT disaster readiness tools.'],
  'force-password-change': ['Choose a Password | SAFE-ALERT', 'Replace the temporary SAFE-ALERT password before continuing.'],
  dashboard: ['Dashboard | SAFE-ALERT', 'View community readiness and emergency coordination information.'],
  profile: ['Profile | SAFE-ALERT', 'Manage your SAFE-ALERT profile and account security.'],
  accounts: ['Accounts | SAFE-ALERT', 'Manage SAFE-ALERT user accounts.'],
  households: ['Households | SAFE-ALERT', 'View and manage household readiness records.'],
  'household-new': ['Add Household | SAFE-ALERT', 'Create household readiness records.'],
  'household-edit': ['Edit Household | SAFE-ALERT', 'Update household readiness records.'],
  'household-detail': ['Household Details | SAFE-ALERT', 'View household details and family members.'],
  'evacuation-centers': ['Evacuation Centers | SAFE-ALERT', 'View evacuation centers and their readiness information.'],
  'evacuation-center-new': ['Add Evacuation Center | SAFE-ALERT', 'Add an evacuation center to SAFE-ALERT.'],
  'evacuation-center-edit': ['Edit Evacuation Center | SAFE-ALERT', 'Update evacuation center information.'],
  'evacuation-center-detail': ['Evacuation Center Details | SAFE-ALERT', 'View evacuation center details and check-ins.'],
  announcements: ['Announcements | SAFE-ALERT', 'Read community safety announcements and advisories.'],
  'announcement-detail': ['Announcement Details | SAFE-ALERT', 'Read the full community safety announcement or advisory.'],
  'announcement-new': ['New Announcement | SAFE-ALERT', 'Create a community safety announcement.'],
  'announcement-edit': ['Edit Announcement | SAFE-ALERT', 'Update a community safety announcement.'],
  'sms-notifications': ['SMS Broadcasts | SAFE-ALERT', 'Send and review emergency SMS broadcasts.'],
  'hazard-maps': ['Hazard Maps | SAFE-ALERT', 'View hazard map references for Baclayon, Bohol.'],
  'hazard-map-new': ['Add Hazard Map | SAFE-ALERT', 'Add a hazard map reference.'],
  'hazard-map-edit': ['Edit Hazard Map | SAFE-ALERT', 'Update a hazard map reference.'],
  'hazard-map-preview': ['Hazard Map Preview | SAFE-ALERT', 'Preview a hazard map reference.'],
  'hazard-map-noah': ['Project NOAH Hazard Map | SAFE-ALERT', 'Explore Project NOAH hazard information.'],
  'hazard-map-interactive': ['Interactive Hazard Map | SAFE-ALERT', 'Explore interactive hazard information.'],
  reports: ['Reports | SAFE-ALERT', 'View and download SAFE-ALERT reports.'],
  'situation-reports': ['Situation Reports | SAFE-ALERT', 'Review and submit barangay situation reports for active disasters.'],
  'disaster-management': ['Disaster Management | SAFE-ALERT', 'Declare disasters and maintain their impact records.'],
  archives: ['Archives | SAFE-ALERT', 'View and restore archived records.'],
  'household-import': ['Import Households | SAFE-ALERT', 'Import household records from the RBI workbook.'],
  'audit-logs': ['Audit Logs | SAFE-ALERT', 'Review SAFE-ALERT account and security activity.'],
}

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.afterEach((to) => {
  const [title, description] = pageMeta[to.name] || [to.meta.title || 'SAFE-ALERT', to.meta.description || 'SAFE-ALERT community disaster readiness system for Baclayon, Bohol.']
  document.title = title
  document.querySelector('meta[name="description"]')?.setAttribute('content', description)
})

export function getRouteAccessDecision(to, authStore) {
  // A generated temporary password only unlocks the change-password screen.
  if (authStore.isAuthenticated && authStore.mustChangePassword) {
    return to.name === 'force-password-change' ? null : { name: 'force-password-change' }
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'login' }
  } else if (to.meta.roles && !hasAnyRole(authStore.user, to.meta.roles)) {
    return authStore.user?.role ? { name: 'dashboard' } : { name: 'not-found' }
  } else if (['access-select', 'login'].includes(to.name) && authStore.isAuthenticated) {
    return { name: 'dashboard' }
  } else if (to.name === 'login' && !to.query.access) {
    return { name: 'access-select' }
  }

  return null
}

router.beforeEach((to, _from, next) => {
  const decision = getRouteAccessDecision(to, useAuthStore())
  if (decision) next(decision)
  else next()
})

export default router
