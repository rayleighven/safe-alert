<template>
  <div class="sa-resident-theme min-h-screen bg-canvas text-ink">
    <a
      href="#resident-main"
      class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-3 focus:text-sm focus:font-semibold focus:text-ink focus:shadow-[var(--sa-shadow-2)]"
    >
      Skip to content
    </a>

    <header class="sticky top-0 z-30 border-b border-white/10 bg-navy text-ink-inverse shadow-card">
      <div class="mx-auto flex min-h-[68px] w-full items-center justify-between gap-3 px-4 py-2.5 sm:gap-5 sm:px-6 lg:gap-7 lg:px-8 lg:py-3 2xl:px-12">
        <router-link
          :to="{ name: 'landing' }"
          class="flex min-h-11 shrink-0 items-center gap-2.5 rounded-lg pr-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white sm:gap-3"
          aria-label="SAFE-ALERT landing page"
        >
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface shadow-sm">
            <img :src="logo" alt="" class="h-8 w-8 object-contain" />
          </span>
          <span class="leading-tight">
            <span class="block text-[15px] font-bold tracking-[0.01em] text-white sm:text-base">SAFE-ALERT</span>
            <span class="mt-0.5 block text-[11px] font-medium text-ink-inverse-faint">Baclayon community safety</span>
          </span>
        </router-link>

        <!-- Desktop navigation mirrors the resident mobile tabs. -->
        <nav class="hidden min-w-0 flex-1 items-center justify-between gap-1 rounded-2xl border border-white/10 bg-surface/[0.06] p-1.5 lg:flex" aria-label="Resident sections">
          <router-link
            v-for="item in desktopLinks"
            :key="item.to"
            :to="item.to"
            class="res-nav-link flex-1 justify-center"
            :aria-current="isCurrent(item.match) ? 'page' : undefined"
          >
            <svg class="h-[18px] w-[18px] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" :d="item.icon" />
            </svg>
            <span class="whitespace-nowrap">{{ item.label }}</span>
            <span
              v-if="item.key === 'announcements' && unreadUpdateCount"
              class="ml-1.5 inline-flex min-w-5 items-center justify-center rounded-full bg-ochre-soft px-1.5 py-0.5 text-[11px] font-bold leading-none text-ochre-strong"
            >{{ unreadUpdateCount > 99 ? '99+' : unreadUpdateCount }}</span>
          </router-link>
        </nav>

        <div ref="profileMenuRef" class="relative ml-auto shrink-0 lg:ml-0">
          <button
            type="button"
            class="flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-xl px-1.5 text-sm font-semibold text-ink-inverse transition-colors hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white lg:justify-start lg:px-2"
            :aria-expanded="isProfileMenuOpen"
            aria-haspopup="true"
            aria-label="Open account menu"
            @click="toggleProfileMenu"
          >
            <span class="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full border border-white/40 bg-white/10 text-xs font-bold text-white shadow-sm" aria-hidden="true">
              <MediaImage v-if="authStore.user?.avatar" :src="authStore.user.avatar" alt="" class="h-full w-full object-cover">
                <template #fallback>{{ userInitials }}</template>
              </MediaImage>
              <span v-else>{{ userInitials }}</span>
            </span>
            <span class="hidden text-left xl:block">
              <span class="block max-w-40 truncate leading-tight">{{ displayName }}</span>
              <span class="mt-0.5 block text-xs font-medium leading-tight text-ink-inverse-faint">Profile settings</span>
            </span>
            <svg class="hidden h-4 w-4 text-ink-inverse-faint transition-transform duration-150 lg:block" :class="{ 'rotate-180': isProfileMenuOpen }" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
            </svg>
          </button>

          <div
            v-if="isProfileMenuOpen"
            class="absolute right-0 top-full z-40 mt-2 w-56 overflow-hidden rounded-lg border border-line bg-surface py-1.5 text-ink shadow-[var(--sa-shadow-2)]"
            @keydown.esc="closeProfileMenu"
          >
            <div class="border-b border-line px-3.5 py-2.5">
              <p class="truncate text-sm font-semibold">{{ displayName }}</p>
              <p class="truncate text-xs text-ink-faint">{{ authStore.user?.role || 'Resident' }}</p>
            </div>
            <router-link to="/profile" class="resident-account-menu-link" @click="closeProfileMenu">
              <svg class="h-4 w-4 text-ink-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" />
              </svg>
              <span>Profile settings</span>
            </router-link>
            <button type="button" class="resident-account-menu-link text-danger hover:bg-danger-soft hover:text-danger" @click="handleSignOutRequest">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9" />
              </svg>
              <span>Sign out</span>
            </button>
          </div>
        </div>
      </div>
    </header>

    <!-- Persistent emergency band: lives in the shell, so it survives every tab change. -->
    <div v-if="urgentAnnouncement" class="border-b border-danger-line bg-danger-soft" role="alert">
      <div class="flex w-full items-start gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <span class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-danger text-sm font-bold text-white" aria-hidden="true">!</span>
        <div class="min-w-0 flex-1">
          <p class="text-[11px] font-semibold uppercase tracking-[0.12em] text-danger">Emergency</p>
          <p class="mt-0.5 line-clamp-2 text-[15px] font-semibold leading-snug text-ink">{{ urgentAnnouncement.title }}</p>
        </div>
        <router-link
          to="/announcements"
          class="shrink-0 self-center rounded-md px-2 py-2 text-sm font-semibold text-danger underline decoration-danger/40 underline-offset-4 transition-colors hover:decoration-danger focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        >
          View
        </router-link>
      </div>
    </div>

    <main
      id="resident-main"
      class="w-full px-4 pb-[calc(5.5rem+env(safe-area-inset-bottom,0px))] pt-5 sm:px-6 sm:pt-6 lg:px-8 lg:pb-12"
    >
      <slot />
    </main>

    <BottomTabs @more="showMore = true" />

    <MoreSheet
      v-if="showMore"
      @close="showMore = false"
      @signout="handleSignOutRequest"
    />

    <ConfirmActionDialog
      v-if="showLogoutConfirm"
      title="Log out of SAFE-ALERT?"
      message="You will need to sign in again to access your account."
      confirm-label="Log out"
      title-id="resident-logout-confirmation"
      @cancel="showLogoutConfirm = false"
      @confirm="confirmLogout"
    />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getPostSignOutRoute } from '@/services/rememberedSignIn'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import BottomTabs from '@/components/resident/BottomTabs.vue'
import MoreSheet from '@/components/resident/MoreSheet.vue'
import MediaImage from '@/components/MediaImage.vue'
import { findUrgentAnnouncement } from '@/services/announcementUrgency'
import logo from '@/assets/images/safe-alert-logo.png'
import * as announcementsApi from '@/services/announcementsApi'
import { listResults } from '@/services/api'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const showLogoutConfirm = ref(false)
const showMore = ref(false)
const isProfileMenuOpen = ref(false)
const profileMenuRef = ref(null)
const unreadUpdateCount = ref(0)
const announcements = ref([])
const announcementsSeenKey = computed(() => `safe-alert:resident-updates-seen:${authStore.user?.user_id || 'resident'}`)
let updatesPollTimer

const displayName = computed(() => authStore.user?.first_name || authStore.user?.username || 'Resident')
const userInitials = computed(() => displayName.value.slice(0, 2).toUpperCase() || 'R')

const desktopLinks = [
  { key: 'home', label: 'Home', to: '/dashboard', icon: 'm3 10.5 9-7 9 7V20a1 1 0 0 1-1 1h-4.5v-6h-7v6H4a1 1 0 0 1-1-1V10.5Z', match: (path) => path === '/dashboard' },
  { key: 'household', label: 'Household', to: '/households', icon: 'M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75', match: (path) => path.startsWith('/households') },
  { key: 'centers', label: 'Centers', to: '/evacuation-centers', icon: 'm3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6', match: (path) => path.startsWith('/evacuation-centers') },
  { key: 'announcements', label: 'Announcements', to: '/announcements', icon: 'M4 11v2a2 2 0 0 0 2 2h2l5 4V5l-5 4H6a2 2 0 0 0-2 2Zm11.5-3.5a5 5 0 0 1 0 9', match: (path) => path.startsWith('/announcements') },
  { key: 'maps', label: 'Hazard maps', to: '/hazard-maps', icon: 'm9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15', match: (path) => path.startsWith('/hazard-maps') },
]

const urgentAnnouncement = computed(() => findUrgentAnnouncement(announcements.value))

function isCurrent(match) {
  return match(route.path)
}

function getSeenAnnouncementIds() {
  try {
    const stored = localStorage.getItem(announcementsSeenKey.value)
    return stored === null ? null : new Set(JSON.parse(stored))
  } catch {
    return new Set()
  }
}

async function refreshUpdateCount() {
  try {
    const response = await announcementsApi.listAnnouncements({ page_size: 20 })
    const items = listResults(response)
    announcements.value = items
    const currentIds = items.map((item) => item.announcement_id).filter(Boolean)
    let seenIds = getSeenAnnouncementIds()

    // Use the current feed as a baseline on first visit; only later posts are new.
    if (seenIds === null) {
      seenIds = new Set(currentIds)
      localStorage.setItem(announcementsSeenKey.value, JSON.stringify([...seenIds]))
    }

    if (route.path === '/announcements') {
      currentIds.forEach((id) => seenIds.add(id))
      localStorage.setItem(announcementsSeenKey.value, JSON.stringify([...seenIds]))
      unreadUpdateCount.value = 0
      return
    }

    unreadUpdateCount.value = currentIds.filter((id) => !seenIds.has(id)).length
  } catch {
    // Keep the last known count and announcement if the feed is unavailable.
  }
}

watch(() => route.path, (path) => {
  closeProfileMenu()
  if (path === '/announcements') refreshUpdateCount()
})

function toggleProfileMenu() {
  isProfileMenuOpen.value = !isProfileMenuOpen.value
}

function closeProfileMenu() {
  isProfileMenuOpen.value = false
}

function handleDocumentClick(event) {
  if (profileMenuRef.value && !profileMenuRef.value.contains(event.target)) {
    closeProfileMenu()
  }
}

onMounted(() => {
  document.addEventListener('click', handleDocumentClick)
  refreshUpdateCount()
  updatesPollTimer = window.setInterval(refreshUpdateCount, 60_000)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', handleDocumentClick)
  window.clearInterval(updatesPollTimer)
})

function handleSignOutRequest() {
  closeProfileMenu()
  showMore.value = false
  showLogoutConfirm.value = true
}

async function confirmLogout() {
  showLogoutConfirm.value = false
  await authStore.logout()
  router.push(getPostSignOutRoute())
}
</script>

<style scoped>
.res-nav-link {
  @apply inline-flex min-h-11 items-center gap-1.5 rounded-xl px-2 text-xs font-semibold text-ink-inverse-muted transition-colors duration-150 hover:bg-white/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white sm:px-2.5 2xl:gap-2 2xl:px-4 2xl:text-sm;
}

.res-nav-link[aria-current='page'] {
  @apply bg-surface text-navy-strong shadow-sm;
}

.resident-account-menu-link {
  @apply flex min-h-11 w-full items-center gap-2.5 px-3.5 py-2.5 text-left text-sm font-medium text-ink-secondary transition-colors hover:bg-sunken hover:text-ink;
}
</style>
