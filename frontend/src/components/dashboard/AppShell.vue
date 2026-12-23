<template>
  <!--
    Pinned to the visual viewport: the shell itself never scrolls, so the
    sidebar always runs the full height and the document cannot scroll behind
    it. Only the <main> pane scrolls, which is what keeps long tables (e.g. the
    accounts list) from dragging the sidebar up with them.
  -->
  <div class="sa-app-shell fixed inset-0 flex h-screen min-h-0 w-full overflow-clip bg-paper">
    <a
      href="#staff-main"
      class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-3 focus:text-sm focus:font-semibold focus:text-ink focus:shadow-[var(--sa-shadow-2)]"
    >
      Skip to content
    </a>

    <Sidebar />

    <div class="flex min-h-0 min-w-0 flex-1 flex-col overflow-clip">
      <TopBar />
      <main id="staff-main" class="sa-app-main min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain p-4 sm:p-6 lg:px-8 lg:py-6 2xl:px-10">
        <div class="w-full min-w-0">
          <slot />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from 'vue'
import Sidebar from '@/components/dashboard/Sidebar.vue'
import TopBar from '@/components/dashboard/TopBar.vue'
import { useAnnouncementsStore } from '@/stores/announcements'

const announcementsStore = useAnnouncementsStore()
let unreadPollTimer

function handleVisibilityChange() {
  if (document.visibilityState === 'visible') {
    announcementsStore.refreshUnreadCount()
  }
}

onMounted(() => {
  document.addEventListener('visibilitychange', handleVisibilityChange)
  announcementsStore.refreshUnreadCount()
  unreadPollTimer = window.setInterval(() => {
    announcementsStore.refreshUnreadCount()
  }, 60_000)
})

onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  window.clearInterval(unreadPollTimer)
})
</script>
