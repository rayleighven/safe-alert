<template>
  <nav
    class="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface lg:hidden"
    style="padding-bottom: env(safe-area-inset-bottom, 0px)"
    aria-label="Resident tabs"
  >
    <ul class="grid grid-cols-5">
      <li v-for="tab in tabs" :key="tab.key">
        <router-link
          :to="tab.to"
          class="relative flex min-h-[56px] flex-col items-center justify-center gap-1 px-1 pb-1.5 pt-2 transition-colors duration-150 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          :class="activeKey === tab.key ? 'text-ink' : 'text-ink-muted hover:text-ink'"
          :aria-current="activeKey === tab.key ? 'page' : undefined"
        >
          <span
            v-if="activeKey === tab.key"
            class="absolute inset-x-5 top-0 h-0.5 rounded-full bg-ochre"
            aria-hidden="true"
          />
          <span class="relative inline-flex">
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" :d="tab.icon" />
            </svg>
            <AnnouncementBadge
              v-if="tab.key === 'announcements'"
              :count="unreadCount"
              ring-class="ring-2 ring-surface"
            />
          </span>
          <span class="max-w-full text-center text-[10px] font-semibold leading-tight sm:text-[11px]">{{ tab.label }}</span>
        </router-link>
      </li>

      <li>
        <button
          type="button"
          class="relative flex min-h-[56px] w-full flex-col items-center justify-center gap-1 px-1 pb-1.5 pt-2 transition-colors duration-150 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          :class="activeKey === 'more' ? 'text-ink' : 'text-ink-muted hover:text-ink'"
          aria-haspopup="dialog"
          @click="$emit('more')"
        >
          <span
            v-if="activeKey === 'more'"
            class="absolute inset-x-5 top-0 h-0.5 rounded-full bg-ochre"
            aria-hidden="true"
          />
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 7h16M4 12h16M4 17h16" />
          </svg>
          <span class="text-[11px] font-semibold leading-none">More</span>
        </button>
      </li>
    </ul>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAnnouncementsStore } from '@/stores/announcements'
import AnnouncementBadge from '@/components/announcements/AnnouncementBadge.vue'

defineEmits(['more'])

const route = useRoute()
const announcementsStore = useAnnouncementsStore()
const unreadCount = computed(() => announcementsStore.unreadCount)

const tabs = [
  { key: 'home', label: 'Home', to: '/dashboard', icon: 'm3 10.5 9-7 9 7V20a1 1 0 0 1-1 1h-4.5v-6h-7v6H4a1 1 0 0 1-1-1V10.5Z' },
  { key: 'household', label: 'Household', to: '/households', icon: 'M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75' },
  { key: 'centers', label: 'Centers', to: '/evacuation-centers', icon: 'm3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6' },
  { key: 'announcements', label: 'Announcements', to: '/announcements', icon: 'M4 11v2a2 2 0 0 0 2 2h2l5 4V5l-5 4H6a2 2 0 0 0-2 2Zm11.5-3.5a5 5 0 0 1 0 9' },
]

// Household detail keeps Household active, center detail keeps Centers active,
// and anything reachable from the More sheet highlights the More tab.
const activeKey = computed(() => {
  const path = route.path
  if (path === '/dashboard') return 'home'
  if (path.startsWith('/households')) return 'household'
  if (path.startsWith('/evacuation-centers')) return 'centers'
  if (path.startsWith('/announcements')) return 'announcements'
  return 'more'
})
</script>
