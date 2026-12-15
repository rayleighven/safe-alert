<template>
  <aside class="hidden h-full w-[var(--sa-sidebar-w)] shrink-0 flex-col bg-navy-chrome text-ink-inverse lg:flex">
    <!-- Brand Header -->
    <div class="flex h-[72px] shrink-0 items-center gap-3 border-b border-line-inverse px-5">
      <router-link
        :to="{ name: 'landing' }"
        class="flex min-w-0 items-center gap-3 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        aria-label="SAFE-ALERT landing page"
      >
        <img :src="safeAlertLogo" alt="" class="h-9 w-9 shrink-0 object-contain" />
        <div class="min-w-0">
          <p class="text-[15px] font-bold leading-tight tracking-wide text-white">SAFE-ALERT</p>
          <p class="mt-0.5 text-xs font-medium text-ink-inverse-faint">Baclayon, Bohol</p>
        </div>
      </router-link>
    </div>

    <!-- Navigation List -->
    <nav class="min-h-0 flex-1 overflow-y-auto px-3 py-4" aria-label="Main sidebar navigation">
      <p class="nav-section">Overview</p>
      <router-link :to="{ name: 'dashboard' }" class="nav-link" active-class="nav-link-active">
        <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <rect x="3" y="3" width="7" height="7" rx="1.5" />
          <rect x="14" y="3" width="7" height="7" rx="1.5" />
          <rect x="14" y="14" width="7" height="7" rx="1.5" />
          <rect x="3" y="14" width="7" height="7" rx="1.5" />
        </svg>
        <span>Dashboard</span>
      </router-link>

      <template v-if="canViewHouseholds">
        <p class="nav-section">Household Records</p>
        <router-link to="/households" class="nav-link" active-class="nav-link-active">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75" />
          </svg>
          <span>Household Records</span>
        </router-link>
      </template>

      <p class="nav-section">Response Operations</p>
      <router-link to="/evacuation-centers" class="nav-link" active-class="nav-link-active">
        <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" />
        </svg>
        <span>Evacuation Centers</span>
      </router-link>
      <router-link to="/hazard-maps" class="nav-link" active-class="nav-link-active">
        <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" />
        </svg>
        <span>Hazard Maps</span>
      </router-link>

      <p class="nav-section">Communication</p>
      <router-link to="/announcements" class="nav-link" active-class="nav-link-active">
        <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 11v2a2 2 0 0 0 2 2h2l5 4V5l-5 4H6a2 2 0 0 0-2 2Zm11.5-3.5a5 5 0 0 1 0 9" />
        </svg>
        <span>Announcements</span>
      </router-link>
      <router-link v-if="canViewSmsBroadcasts" to="/sms-notifications" class="nav-link" active-class="nav-link-active">
        <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M21 11.5a8.4 8.4 0 0 1-9 8.5 9.7 9.7 0 0 1-4.2-1L3 20l1.1-4A8.4 8.4 0 0 1 3 11.5 8.5 8.5 0 0 1 12 3a8.5 8.5 0 0 1 9 8.5Z" />
        </svg>
        <span class="flex-1">SMS Broadcasts</span>
      </router-link>

      <template v-if="canViewReports || isSecretary">
        <p class="nav-section">Administration</p>
        <router-link v-if="canViewReports" to="/reports" class="nav-link" active-class="nav-link-active">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 3h9l3 3v15H6V3Zm3 8h6m-6 4h6m-6-8h2" />
          </svg>
          <span>Reports</span>
        </router-link>
        <router-link v-if="isSecretary" to="/archives" class="nav-link" active-class="nav-link-active">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M20.25 7.5l-.625 10.632a2.25 2.25 0 0 1-2.247 2.118H6.622a2.25 2.25 0 0 1-2.247-2.118L3.75 7.5M10 11.25h4M3.375 7.5h17.25c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125z" />
          </svg>
          <span>Archives</span>
        </router-link>
        <router-link v-if="isSecretary" to="/accounts" class="nav-link" active-class="nav-link-active">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m12-11a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm2 3.5a4 4 0 0 1 0 7" />
          </svg>
          <span>User Accounts</span>
        </router-link>
        <router-link v-if="isSecretary" to="/audit-logs" class="nav-link" active-class="nav-link-active">
          <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9 5h9M9 12h9M9 19h9M4 5h.01M4 12h.01M4 19h.01" />
          </svg>
          <span>Audit Log</span>
        </router-link>
      </template>
    </nav>

    <!-- Bottom User Profile Footer -->
    <div class="shrink-0 border-t border-line-inverse p-3">
      <div class="flex items-center justify-between gap-2 rounded-md bg-white/5 p-2 transition-colors hover:bg-white/10">
        <router-link
          to="/profile"
          class="flex min-w-0 flex-1 items-center gap-3 rounded-md p-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
          aria-label="View user profile"
        >
          <div class="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-md bg-white/10 text-xs font-bold text-white">
            <MediaImage v-if="authStore.user?.avatar" :src="authStore.user.avatar" alt="" class="h-full w-full object-cover"><template #fallback>{{ userInitials }}</template></MediaImage>
            <span v-else>{{ userInitials }}</span>
          </div>
          <div class="min-w-0 flex-1">
            <p class="truncate text-sm font-semibold text-white">{{ displayName }}</p>
            <p class="truncate text-xs text-ink-inverse-faint">{{ authStore.user?.role }}</p>
          </div>
        </router-link>
        <button
          type="button"
          class="flex h-11 w-11 items-center justify-center rounded-md text-ink-inverse-muted transition-colors hover:bg-white/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
          title="Log out"
          aria-label="Log out of SAFE-ALERT"
          @click="showLogoutConfirm = true"
        >
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9" />
          </svg>
        </button>
      </div>
    </div>

    <!-- Confirm Logout Dialog -->
    <ConfirmActionDialog
      v-if="showLogoutConfirm"
      title="Log out of SAFE-ALERT?"
      message="You will need to sign in again to access your account."
      confirm-label="Log out"
      title-id="sidebar-logout-confirmation"
      @cancel="showLogoutConfirm = false"
      @confirm="confirmLogout"
    />
  </aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import safeAlertLogo from '@/assets/images/safe-alert-logo.png'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import MediaImage from '@/components/MediaImage.vue'

const authStore = useAuthStore()
const router = useRouter()
const showLogoutConfirm = ref(false)

const role = computed(() => authStore.user?.role)
const displayName = computed(() => authStore.user?.first_name || authStore.user?.username || 'User')
const userInitials = computed(() => displayName.value?.slice(0, 2).toUpperCase() || 'U')

const canViewHouseholds = computed(() => ['Barangay Secretary', 'Barangay Kagawad/Tanod', 'Barangay Healthworker', 'BDRRMC Chairperson', 'MDRRMO Officer', 'Resident'].includes(role.value))
const canViewSmsBroadcasts = computed(() => ['Barangay Secretary', 'BDRRMC Chairperson', 'Barangay Kagawad/Tanod', 'MDRRMO Officer'].includes(role.value))
const canViewReports = computed(() => ['Barangay Secretary', 'Barangay Kagawad/Tanod', 'Barangay Healthworker', 'BDRRMC Chairperson', 'MDRRMO Officer', 'Resident'].includes(role.value))
const isSecretary = computed(() => role.value === 'Barangay Secretary')

async function confirmLogout() {
  showLogoutConfirm.value = false
  await authStore.logout()
  router.push({ name: 'login' })
}
</script>

<style scoped>
.nav-link {
  @apply relative mb-0.5 flex min-h-tap items-center gap-3 rounded-md px-3 text-[15px] font-medium text-ink-inverse-muted transition-colors duration-150 hover:bg-white/5 hover:text-white;
}

.nav-link-active {
  @apply bg-white/10 font-semibold text-white;
}

.nav-link-active::before {
  content: '';
  @apply absolute bottom-2 left-0 top-2 w-[3px] rounded-full bg-ochre;
}

.nav-section {
  @apply mb-1.5 mt-5 px-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-inverse-faint first:mt-0;
}
</style>
