<template>
  <div class="min-h-screen bg-[#f3f7f5] text-slate-900">
    <a href="#resident-main" class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-3 focus:shadow-lg">Skip to content</a>
    <header class="border-b border-emerald-950/20 bg-[#123c43] text-white shadow-sm">
      <div class="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-x-8 gap-y-3 px-4 py-3 sm:px-6 lg:px-10">
        <router-link :to="{ name: 'dashboard' }" class="flex min-h-11 items-center gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-emerald-700">
          <img :src="logo" alt="" class="h-10 w-10 object-contain" />
          <span class="leading-tight">
            <span class="block text-base font-extrabold tracking-tight text-white">SAFE-ALERT</span>
            <span class="block text-xs font-medium text-emerald-50/75">Baclayon community safety</span>
          </span>
        </router-link>

        <nav aria-label="Resident navigation" class="order-3 -mx-1 flex w-full gap-1 overflow-x-auto pb-0.5 sm:order-none sm:mx-0 sm:w-auto sm:flex-1 sm:justify-center">
          <router-link
            v-for="item in links"
            :key="item.to"
            :to="item.to"
            class="resident-link"
            :aria-label="item.label === 'Updates' && unreadUpdateCount ? `Updates, ${unreadUpdateCount} new` : undefined"
          >
            <span>{{ item.label }}</span>
            <span
              v-if="item.label === 'Updates' && unreadUpdateCount"
              class="update-count"
              :class="route.path === item.to ? 'bg-[#123c43] text-white' : 'bg-[#f6bd60] text-[#123c43]'"
              aria-hidden="true"
            >{{ unreadUpdateCount > 99 ? '99+' : unreadUpdateCount }}</span>
          </router-link>
        </nav>

        <div class="flex items-center gap-2">
          <router-link to="/profile" class="hidden min-h-11 items-center rounded-lg px-3 text-sm font-semibold text-emerald-50 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white sm:inline-flex">
            {{ displayName }}
          </router-link>
          <button type="button" class="min-h-11 rounded-lg border border-white/35 px-3 text-sm font-semibold text-white transition hover:border-white/60 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white" @click="showLogoutConfirm = true">
            Sign out
          </button>
        </div>
      </div>
    </header>

    <main id="resident-main" class="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 sm:py-8 lg:px-10">
      <slot />
    </main>

    <ConfirmActionDialog
      v-if="showLogoutConfirm"
      title="Log out of SAFE-ALERT?"
      message="You will need to sign in again to access your account."
      confirm-label="Log out"
      confirm-class="bg-red-600 hover:bg-red-700"
      title-id="resident-logout-confirmation"
      @cancel="showLogoutConfirm = false"
      @confirm="confirmLogout"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import logo from '@/assets/images/safe-alert-logo.png'
import * as announcementsApi from '@/services/announcementsApi'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const showLogoutConfirm = ref(false)
const unreadUpdateCount = ref(0)
const announcementsSeenKey = computed(() => `safe-alert:resident-updates-seen:${authStore.user?.user_id || 'resident'}`)
let updatesPollTimer
const displayName = computed(() => authStore.user?.first_name || authStore.user?.username || 'Resident')
const links = [
  { label: 'Home', to: '/dashboard' },
  { label: 'My household', to: '/households' },
  { label: 'Evacuation centers', to: '/evacuation-centers' },
  { label: 'Hazard maps', to: '/hazard-maps' },
  { label: 'Updates', to: '/announcements' },
  { label: 'Profile', to: '/profile' },
]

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
    const response = await announcementsApi.listAnnouncements()
    const announcements = Array.isArray(response.data) ? response.data : []
    const currentIds = announcements.map((item) => item.announcement_id).filter(Boolean)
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
    // Keep the last known count if announcements are temporarily unavailable.
  }
}

watch(() => route.path, (path) => {
  if (path === '/announcements') refreshUpdateCount()
})

onMounted(() => {
  refreshUpdateCount()
  updatesPollTimer = window.setInterval(refreshUpdateCount, 60_000)
})

onUnmounted(() => window.clearInterval(updatesPollTimer))

async function confirmLogout() {
  showLogoutConfirm.value = false
  await authStore.logout()
  router.push({ name: 'login' })
}
</script>

<style scoped>
.resident-link {
  @apply inline-flex min-h-11 shrink-0 items-center rounded-lg px-3 text-sm font-semibold text-emerald-50/85 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-white;
}

.resident-link.router-link-active {
  @apply bg-[#f6bd60] text-[#123c43] hover:bg-[#ffd27e] hover:text-[#123c43];
}

.update-count {
  @apply inline-flex min-w-5 items-center justify-center rounded-full px-1.5 py-0.5 text-[10px] font-extrabold tabular-nums;
}
</style>
