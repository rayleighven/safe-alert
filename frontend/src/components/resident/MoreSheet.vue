<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-40 bg-[rgba(16,26,36,0.55)]" @click="requestClose" />

    <div
      ref="panel"
      role="dialog"
      aria-modal="true"
      aria-labelledby="resident-more-title"
      tabindex="-1"
      class="fixed inset-x-0 bottom-0 z-50 max-h-[85vh] overflow-y-auto rounded-t-2xl border-t border-line bg-surface px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom,0px))] pt-3 shadow-[var(--sa-shadow-2)] outline-none sm:left-1/2 sm:right-auto sm:w-[26rem] sm:-translate-x-1/2 sm:rounded-2xl sm:border sm:pb-5"
    >
      <div class="mx-auto mb-3 h-1 w-10 rounded-full bg-line-strong" aria-hidden="true" />

      <div class="flex items-center justify-between gap-4">
        <h2 id="resident-more-title" class="text-lg font-semibold tracking-tight text-ink">More</h2>
        <button
          type="button"
          class="-mr-1 flex h-11 w-11 items-center justify-center rounded-md text-ink-muted transition-colors hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          aria-label="Close menu"
          @click="requestClose"
        >
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <ul class="mt-1 divide-y divide-line">
        <li v-for="item in links" :key="item.to">
          <router-link
            :to="item.to"
            class="flex min-h-[56px] items-center gap-3 rounded-md text-[15px] font-semibold text-ink transition-colors hover:bg-sunken focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            @click="requestClose"
          >
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-navy-soft text-navy" aria-hidden="true">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                <path stroke-linecap="round" stroke-linejoin="round" :d="item.icon" />
              </svg>
            </span>
            <span class="flex-1">{{ item.label }}</span>
            <span class="text-ink-faint" aria-hidden="true">→</span>
          </router-link>
        </li>
      </ul>

      <p class="mt-4 rounded-lg border border-line bg-sunken px-3.5 py-3 text-sm leading-relaxed text-ink-muted">
        {{ locationLabel }}
      </p>

      <button
        type="button"
        class="mt-3 flex min-h-[52px] w-full items-center justify-center gap-2 rounded-lg border border-danger-line bg-danger-soft text-[15px] font-semibold text-danger transition-colors hover:border-danger focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        @click="$emit('signout')"
      >
        <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9" />
        </svg>
        Sign out
      </button>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useFocusTrap } from '@/composables/useFocusTrap'

const emit = defineEmits(['close', 'signout'])

const authStore = useAuthStore()
const panel = ref(null)

const links = [
  { label: 'Hazard maps', to: '/hazard-maps', icon: 'm9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15' },
  { label: 'My household report', to: '/reports', icon: 'M6 3h9l3 3v15H6V3Zm3 8h6m-6 4h6m-6-8h2' },
  { label: 'Profile settings', to: '/profile', icon: 'M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z' },
]

const locationLabel = computed(() => {
  const barangay = authStore.user?.barangay_name
  return barangay ? `Barangay ${barangay} · Baclayon, Bohol` : 'Baclayon, Bohol'
})

function requestClose() {
  emit('close')
}

useFocusTrap(panel, () => true, { onEscape: requestClose })
</script>
