<template>
  <nav v-if="standalone" class="sa-mobile-navbar sticky top-0 z-30 border-b border-line bg-surface">
    <div class="sa-mobile-navbar-row flex items-center justify-between gap-3 px-4 py-3 sm:px-6">
      <!-- Mobile Logo and Role -->
      <router-link :to="{ name: 'landing' }" class="sa-tap-inline flex min-w-0 items-center gap-2.5 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]" aria-label="SAFE-ALERT landing page" @click="closeMenu">
        <img :src="safeAlertLogo" alt="SAFE-ALERT logo" class="h-9 w-9 shrink-0 object-contain" />
        <div class="min-w-0">
          <span class="block text-base font-bold leading-none tracking-tight text-ink">SAFE-ALERT</span>
          <span class="mt-1 block break-words text-xs font-medium leading-tight text-ink-faint">{{ authStore.user?.role || 'Community Readiness' }}</span>
        </div>
      </router-link>

      <!-- Current Time + Hamburger -->
      <div class="flex shrink-0 items-center gap-2">
        <CurrentDateTime class="hidden sm:flex" />

        <button
          type="button"
          class="flex h-12 w-12 shrink-0 items-center justify-center rounded-md border border-line text-ink-secondary transition-colors hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          :aria-expanded="isMenuOpen"
          aria-controls="mobile-navigation"
          aria-label="Toggle navigation menu"
          @click="isMenuOpen = !isMenuOpen"
        >
          <svg v-if="!isMenuOpen" class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
          </svg>
          <svg v-else class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" />
          </svg>
        </button>
      </div>
    </div>

    <!-- Mobile Navigation Drawer Overlay -->
    <div
      v-if="isMenuOpen"
      class="fixed inset-0 z-40 bg-[rgba(16,26,36,0.55)]"
      @click="closeMenu"
      aria-hidden="true"
    />

    <!-- Mobile Drawer Panel -->
    <div
      v-if="isMenuOpen"
      id="mobile-navigation"
      ref="drawerRef"
      class="sa-mobile-drawer fixed inset-y-0 right-0 z-50 flex w-full max-w-xs flex-col bg-navy-chrome text-ink-inverse shadow-[var(--sa-shadow-2)]"
      role="dialog"
      aria-modal="true"
      aria-label="Mobile Navigation"
      tabindex="-1"
    >
      <!-- Drawer Header -->
      <div class="flex h-16 shrink-0 items-center justify-between border-b border-line-inverse px-4">
        <router-link to="/" class="sa-tap-inline flex items-center gap-2.5 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white" aria-label="SAFE-ALERT landing page" @click="closeMenu">
          <img :src="safeAlertLogo" alt="" class="h-8 w-8 object-contain" />
          <span class="text-base font-bold tracking-wide text-white">SAFE-ALERT</span>
        </router-link>
        <button
          type="button"
          class="flex h-11 w-11 items-center justify-center rounded-md text-ink-inverse-muted transition-colors hover:bg-white/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
          aria-label="Close menu"
          @click="closeMenu"
        >
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <!-- User Card in Drawer -->
      <div class="shrink-0 border-b border-line-inverse bg-white/5 p-4">
        <div class="flex items-center gap-3">
          <div class="flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-md bg-white/10 text-sm font-bold text-white">
            <MediaImage v-if="authStore.user?.avatar" :src="authStore.user.avatar" alt="" class="h-full w-full object-cover"><template #fallback>{{ userInitials }}</template></MediaImage>
            <span v-else>{{ userInitials }}</span>
          </div>
          <div class="min-w-0 flex-1">
            <p class="truncate text-sm font-semibold text-white">{{ displayName }}</p>
            <p class="truncate text-xs text-ink-inverse-faint">{{ authStore.user?.role }}</p>
          </div>
        </div>
      </div>

      <!-- Drawer Nav Links -->
      <div class="flex-1 overflow-y-auto px-3 py-3">
        <router-link :to="{ name: 'dashboard' }" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <rect x="3" y="3" width="7" height="7" rx="1.5" />
            <rect x="14" y="3" width="7" height="7" rx="1.5" />
            <rect x="14" y="14" width="7" height="7" rx="1.5" />
            <rect x="3" y="14" width="7" height="7" rx="1.5" />
          </svg>
          <span>Dashboard</span>
        </router-link>

        <router-link v-if="canViewHouseholds" to="/households" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75" />
          </svg>
          <span>Household Records</span>
        </router-link>

        <router-link v-if="canViewDisasters" to="/disasters" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 3v4m0 10v4M3 12h4m10 0h4M5.64 5.64l2.83 2.83m7.06 7.06 2.83 2.83m0-12.72-2.83 2.83m-7.06 7.06-2.83 2.83" />
            <circle cx="12" cy="12" r="4" />
          </svg>
          <span>Disaster Management</span>
        </router-link>

        <router-link to="/evacuation-centers" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" />
          </svg>
          <span>Evacuation Centers</span>
        </router-link>

        <router-link to="/hazard-maps" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" />
          </svg>
          <span>Hazard Maps</span>
        </router-link>

        <router-link v-if="canViewSituationReports" to="/situation-reports" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M7 3.75h7l4 4V20a1.25 1.25 0 0 1-1.25 1.25h-9.5A1.25 1.25 0 0 1 6 20V5a1.25 1.25 0 0 1 1-1.25Zm6.5.5V8h3.75M9 12h6m-6 3h6m-6 3h4" />
          </svg>
          <span>Situation Reports</span>
        </router-link>

        <router-link to="/announcements" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <span class="relative inline-flex shrink-0">
            <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 11v2a2 2 0 0 0 2 2h2l5 4V5l-5 4H6a2 2 0 0 0-2 2Zm11.5-3.5a5 5 0 0 1 0 9" />
            </svg>
            <AnnouncementBadge :count="unreadAnnouncementCount" ring-class="ring-2 ring-navy-chrome" />
          </span>
          <span>Announcements</span>
        </router-link>

        <router-link v-if="canViewSmsBroadcasts" to="/sms-notifications" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M21 11.5a8.4 8.4 0 0 1-9 8.5 9.7 9.7 0 0 1-4.2-1L3 20l1.1-4A8.4 8.4 0 0 1 3 11.5 8.5 8.5 0 0 1 12 3a8.5 8.5 0 0 1 9 8.5Z" />
          </svg>
          <span>SMS Broadcasts</span>
        </router-link>

        <router-link v-if="canViewReports" to="/reports" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 3h9l3 3v15H6V3Zm3 8h6m-6 4h6m-6-8h2" />
          </svg>
          <span>Reports</span>
        </router-link>

        <router-link v-if="isSecretary" to="/archives" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M20.25 7.5l-.625 10.632a2.25 2.25 0 0 1-2.247 2.118H6.622a2.25 2.25 0 0 1-2.247-2.118L3.75 7.5M10 11.25h4M3.375 7.5h17.25c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125z" />
          </svg>
          <span>Archives</span>
        </router-link>

        <router-link v-if="isSecretary" to="/accounts" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m12-11a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm2 3.5a4 4 0 0 1 0 7" />
          </svg>
          <span>User Accounts</span>
        </router-link>

        <router-link v-if="isSecretary" to="/audit-logs" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9 5h9M9 12h9M9 19h9M4 5h.01M4 12h.01M4 19h.01" />
          </svg>
          <span>Audit Log</span>
        </router-link>

        <router-link to="/profile" class="mobile-nav-link" active-class="mobile-nav-active" @click="closeMenu">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
          </svg>
          <span>Profile Settings</span>
        </router-link>
      </div>

      <!-- Logout Action in Drawer -->
      <div class="shrink-0 border-t border-line-inverse p-4">
        <button
          type="button"
          class="flex min-h-tap w-full items-center justify-center gap-2 rounded-md bg-danger text-sm font-semibold text-ink-inverse transition-colors hover:bg-danger-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
          @click="handleLogout"
        >
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9" />
          </svg>
          <span>Sign Out</span>
        </button>
      </div>
    </div>

    <!-- Confirm Logout Dialog -->
    <ConfirmActionDialog
      v-if="showLogoutConfirm"
      title="Log out of SAFE-ALERT?"
      message="You will need to sign in again to access your account."
      confirm-label="Log out"
      title-id="mobile-logout-confirmation"
      @cancel="showLogoutConfirm = false"
      @confirm="confirmLogout"
    />
  </nav>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useAnnouncementsStore } from '@/stores/announcements'
import { getPostSignOutRoute } from '@/services/rememberedSignIn'
import { getPermissions } from '@/services/permissions'
import { useFocusTrap } from '@/composables/useFocusTrap'
import safeAlertLogo from '@/assets/images/safe-alert-logo.png'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import CurrentDateTime from '@/components/CurrentDateTime.vue'
import MediaImage from '@/components/MediaImage.vue'
import AnnouncementBadge from '@/components/announcements/AnnouncementBadge.vue'

defineProps({
  standalone: { type: Boolean, default: false },
})

const authStore = useAuthStore()
const announcementsStore = useAnnouncementsStore()
const router = useRouter()
const unreadAnnouncementCount = computed(() => announcementsStore.unreadCount)
const isMenuOpen = ref(false)
const showLogoutConfirm = ref(false)
const drawerRef = ref(null)

const permissions = computed(() => getPermissions(authStore.user))
const displayName = computed(() => authStore.user?.first_name || authStore.user?.username || 'User')
const userInitials = computed(() => displayName.value?.slice(0, 2).toUpperCase() || 'U')

const canViewHouseholds = computed(() => permissions.value.canViewHouseholds)
const canViewSmsBroadcasts = computed(() => permissions.value.canViewSms)
const canViewReports = computed(() => permissions.value.canViewReports)
const canViewSituationReports = computed(() => permissions.value.canViewSituationReports)
const canViewDisasters = computed(() => permissions.value.canViewDisasters)
const isSecretary = computed(() => permissions.value.isSecretary)

useFocusTrap(drawerRef, () => isMenuOpen.value, { onEscape: closeMenu })

function handleLogout() {
  closeMenu()
  showLogoutConfirm.value = true
}

async function confirmLogout() {
  showLogoutConfirm.value = false
  announcementsStore.reset()
  await authStore.logout()
  router.push(getPostSignOutRoute())
}

function closeMenu() {
  isMenuOpen.value = false
}
</script>

<style scoped>
.mobile-nav-link {
  @apply mb-0.5 flex min-h-tap items-center gap-3 rounded-md px-3 text-[15px] font-medium text-ink-inverse-muted transition-colors duration-150 hover:bg-white/5 hover:text-white;
}

.mobile-nav-active {
  @apply bg-white/10 font-semibold text-white;
}
</style>
