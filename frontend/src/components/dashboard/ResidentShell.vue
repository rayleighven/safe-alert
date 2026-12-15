<template>
  <div class="min-h-screen bg-canvas text-ink">
    <a
      href="#resident-main"
      class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-3 focus:text-sm focus:font-semibold focus:text-ink focus:shadow-[var(--sa-shadow-2)]"
    >
      Skip to content
    </a>

    <header class="border-b border-navy-strong/40 bg-navy text-ink-inverse">
      <div class="flex w-full items-center gap-4 px-4 py-3 sm:px-6 lg:px-8">
        <router-link
          :to="{ name: 'landing' }"
          class="flex min-h-11 items-center gap-3 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
          aria-label="SAFE-ALERT landing page"
        >
          <img :src="logo" alt="" class="h-10 w-10 shrink-0 object-contain" />
          <span class="leading-tight">
            <span class="block text-base font-bold tracking-tight text-white">SAFE-ALERT</span>
            <span class="block text-xs font-medium text-ink-inverse-faint">Baclayon community safety</span>
          </span>
        </router-link>

        <!-- Desktop navigation: the mobile tab bar's five sections, spelled out. -->
        <nav class="ml-auto hidden items-center gap-1 lg:flex" aria-label="Resident sections">
          <router-link
            v-for="item in desktopLinks"
            :key="item.to"
            :to="item.to"
            class="res-nav-link"
            :aria-current="isCurrent(item.match) ? 'page' : undefined"
          >
            <span>{{ item.label }}</span>
            <span
              v-if="item.key === 'updates' && unreadUpdateCount"
              class="ml-1.5 inline-flex min-w-5 items-center justify-center rounded-full bg-ink-inverse px-1.5 py-0.5 text-[11px] font-bold leading-none text-navy"
            >{{ unreadUpdateCount > 99 ? '99+' : unreadUpdateCount }}</span>
          </router-link>
        </nav>

        <div class="ml-auto flex items-center gap-2 lg:ml-3">
          <router-link
            to="/profile"
            class="hidden min-h-11 items-center rounded-md px-3 text-sm font-semibold text-ink-inverse transition-colors hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white lg:inline-flex"
          >
            {{ displayName }}
          </router-link>
          <button
            type="button"
            class="hidden min-h-11 items-center rounded-md border border-white/35 px-3 text-sm font-semibold text-white transition-colors hover:border-white/60 hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white lg:inline-flex"
            @click="showLogoutConfirm = true"
          >
            Sign out
          </button>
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
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import BottomTabs from '@/components/resident/BottomTabs.vue'
import MoreSheet from '@/components/resident/MoreSheet.vue'
import { findUrgentAnnouncement } from '@/services/announcementUrgency'
import logo from '@/assets/images/safe-alert-logo.png'
import * as announcementsApi from '@/services/announcementsApi'
import { listResults } from '@/services/api'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const showLogoutConfirm = ref(false)
const showMore = ref(false)
const unreadUpdateCount = ref(0)
const announcements = ref([])
const announcementsSeenKey = computed(() => `safe-alert:resident-updates-seen:${authStore.user?.user_id || 'resident'}`)
let updatesPollTimer

const displayName = computed(() => authStore.user?.first_name || authStore.user?.username || 'Resident')

const desktopLinks = [
  { key: 'home', label: 'Home', to: '/dashboard', match: (path) => path === '/dashboard' },
  { key: 'household', label: 'Household', to: '/households', match: (path) => path.startsWith('/households') },
  { key: 'centers', label: 'Centers', to: '/evacuation-centers', match: (path) => path.startsWith('/evacuation-centers') },
  { key: 'updates', label: 'Updates', to: '/announcements', match: (path) => path.startsWith('/announcements') },
  { key: 'maps', label: 'Hazard maps', to: '/hazard-maps', match: (path) => path.startsWith('/hazard-maps') },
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
  if (path === '/announcements') refreshUpdateCount()
})

onMounted(() => {
  refreshUpdateCount()
  updatesPollTimer = window.setInterval(refreshUpdateCount, 60_000)
})

onBeforeUnmount(() => window.clearInterval(updatesPollTimer))

function handleSignOutRequest() {
  showMore.value = false
  showLogoutConfirm.value = true
}

async function confirmLogout() {
  showLogoutConfirm.value = false
  await authStore.logout()
  router.push({ name: 'login' })
}
</script>

<style scoped>
.res-nav-link {
  @apply relative inline-flex min-h-11 items-center rounded-md px-3 text-sm font-semibold text-ink-inverse-muted transition-colors duration-150 hover:bg-white/10 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white;
}

.res-nav-link[aria-current='page'] {
  @apply bg-white/10 text-white;
}

.res-nav-link[aria-current='page']::after {
  content: '';
  @apply absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-ochre;
}
</style>
