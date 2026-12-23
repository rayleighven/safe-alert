<template>
  <div>
    <!-- Mobile Navigation Shell -->
    <div class="lg:hidden">
      <AppNavBar standalone />
    </div>

    <!-- Desktop Operational TopBar -->
    <header class="hidden h-16 items-center justify-between gap-4 border-b border-line bg-surface px-6 lg:flex xl:px-8">
      <!-- Quick Search / Filter Bar -->
      <div class="relative w-80 max-w-full">
        <label for="topbar-search" class="sr-only">Search household records</label>
        <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-ink-faint" aria-hidden="true">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" />
          </svg>
        </span>
        <input
          id="topbar-search"
          v-model="searchQuery"
          type="search"
          placeholder="Search household records…"
          class="h-11 w-full rounded-md border border-line bg-sunken pl-9 pr-3 text-sm font-medium text-ink placeholder:text-ink-faint transition-colors focus:border-navy focus:bg-surface focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)]"
          @keydown.enter="handleSearch"
        />
      </div>

      <!-- Operational Status & User Controls -->
      <div class="flex min-w-0 items-center gap-2.5">
        <!-- Live Clock -->
        <CurrentDateTime />

        <!-- Barangay Location Badge -->
        <div class="flex items-center gap-2 rounded-md border border-line bg-sunken px-3 py-2 text-sm font-medium text-ink-secondary">
          <span class="relative flex h-2 w-2" aria-hidden="true">
            <span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-ok opacity-60" />
            <span class="relative inline-flex h-2 w-2 rounded-full bg-ok" />
          </span>
          <span class="whitespace-nowrap">{{ locationLabel }}</span>
        </div>

        <!-- Advisory Quick Link -->
        <router-link
          to="/announcements"
          class="flex min-h-11 items-center gap-2 rounded-md border border-ochre-line bg-ochre-soft px-3 text-sm font-semibold text-ochre-strong transition-colors hover:bg-ochre-line"
          title="View community announcements and advisories"
        >
          <span class="relative inline-flex shrink-0">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0" />
            </svg>
            <AnnouncementBadge :count="unreadAnnouncementCount" ring-class="ring-2 ring-ochre-soft" />
          </span>
          <span class="whitespace-nowrap">Advisories</span>
        </router-link>

        <!-- Profile Menu Dropdown -->
        <div ref="profileMenuRef" class="relative">
          <button
            type="button"
            class="flex min-h-11 items-center gap-2.5 rounded-md border border-transparent px-1.5 transition-colors hover:border-line hover:bg-sunken focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            :aria-expanded="isProfileMenuOpen"
            aria-haspopup="true"
            @click="toggleProfileMenu"
          >
            <div class="flex h-9 w-9 items-center justify-center overflow-hidden rounded-md border border-line bg-navy-soft text-xs font-bold text-navy">
              <MediaImage v-if="authStore.user?.avatar" :src="authStore.user.avatar" alt="" class="h-full w-full object-cover"><template #fallback>{{ userInitials }}</template></MediaImage>
              <span v-else>{{ userInitials }}</span>
            </div>
            <div class="hidden text-left xl:block">
              <p class="text-sm font-semibold leading-tight text-ink">{{ displayName }}</p>
              <p class="truncate text-xs leading-tight text-ink-faint">{{ authStore.user?.role }}</p>
            </div>
            <svg class="h-4 w-4 text-ink-faint transition-transform duration-150" :class="{ 'rotate-180': isProfileMenuOpen }" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
            </svg>
          </button>

          <div
            v-if="isProfileMenuOpen"
            class="absolute right-0 top-full z-40 mt-2 w-56 overflow-hidden rounded-lg border border-line bg-surface py-1.5 shadow-[var(--sa-shadow-2)]"
            @keydown.esc="closeProfileMenu"
          >
            <div class="border-b border-line px-3.5 py-2.5">
              <p class="text-sm font-semibold text-ink">{{ displayName }}</p>
              <p class="truncate text-xs text-ink-faint">{{ authStore.user?.username || authStore.user?.role }}</p>
            </div>
            <div class="flex flex-col py-1">
              <router-link to="/profile" class="menu-link" @click="closeProfileMenu">
                <svg class="h-4 w-4 text-ink-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
                </svg>
                <span>Profile settings</span>
              </router-link>
              <button type="button" class="menu-link text-danger hover:bg-danger-soft hover:text-danger" @click="handleLogout">
                <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9" />
                </svg>
                <span>Log out</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </header>

    <!-- Logout Confirmation Modal -->
    <ConfirmActionDialog
      v-if="showLogoutConfirm"
      title="Log out of SAFE-ALERT?"
      message="You will need to sign in again to access your account."
      confirm-label="Log out"
      title-id="topbar-logout-confirmation"
      @cancel="showLogoutConfirm = false"
      @confirm="confirmLogout"
    />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useAnnouncementsStore } from '@/stores/announcements'
import { getPostSignOutRoute } from '@/services/rememberedSignIn'
import AppNavBar from '@/components/AppNavBar.vue'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import CurrentDateTime from '@/components/CurrentDateTime.vue'
import MediaImage from '@/components/MediaImage.vue'
import AnnouncementBadge from '@/components/announcements/AnnouncementBadge.vue'

const authStore = useAuthStore()
const announcementsStore = useAnnouncementsStore()
const router = useRouter()
const unreadAnnouncementCount = computed(() => announcementsStore.unreadCount)

const displayName = computed(() => authStore.user?.first_name || authStore.user?.username || 'User')
const userInitials = computed(() => displayName.value?.slice(0, 2).toUpperCase() || 'U')
const locationLabel = computed(() => {
  const barangayName = authStore.user?.barangay_name
  return barangayName ? `Brgy. ${barangayName}` : 'Baclayon, Bohol'
})

const searchQuery = ref('')
const isProfileMenuOpen = ref(false)
const profileMenuRef = ref(null)
const showLogoutConfirm = ref(false)

function handleSearch() {
  const query = searchQuery.value.trim()
  if (!query) return
  router.push({ name: 'households', query: { q: query } })
}

function toggleProfileMenu() {
  isProfileMenuOpen.value = !isProfileMenuOpen.value
}

function closeProfileMenu() {
  isProfileMenuOpen.value = false
}

function handleDocumentClick(event) {
  if (profileMenuRef.value && !profileMenuRef.value.contains(event.target)) {
    isProfileMenuOpen.value = false
  }
}

onMounted(() => document.addEventListener('click', handleDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', handleDocumentClick))

function handleLogout() {
  closeProfileMenu()
  showLogoutConfirm.value = true
}

async function confirmLogout() {
  showLogoutConfirm.value = false
  announcementsStore.reset()
  await authStore.logout()
  router.push(getPostSignOutRoute())
}
</script>

<style scoped>
.menu-link {
  @apply flex w-full items-center gap-2.5 px-3.5 py-2.5 text-left text-sm font-medium text-ink-secondary transition-colors hover:bg-sunken hover:text-ink;
}
</style>
