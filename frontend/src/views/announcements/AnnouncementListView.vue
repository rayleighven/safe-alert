<template>
  <!-- Resident: Barangay Bulletin layout -->
  <div v-if="isResident" class="space-y-5 pb-2">
    <header class="space-y-2">
      <nav class="flex flex-wrap items-center gap-2 text-sm font-medium text-ink-muted" aria-label="Breadcrumb">
        <router-link :to="{ name: 'dashboard' }" class="rounded-sm transition-colors hover:text-navy">SAFE-ALERT</router-link>
        <span class="text-line-strong" aria-hidden="true">/</span>
        <span class="text-ink">Updates</span>
      </nav>
      <h1 class="text-[1.75rem] font-semibold leading-tight tracking-tight text-ink">Community updates</h1>
      <p class="max-w-2xl text-[15px] leading-relaxed text-ink-muted">
        Official emergency advisories, disaster preparedness alerts, and barangay updates.
      </p>
    </header>

    <div class="flex flex-wrap gap-2" role="group" aria-label="Filter updates">
      <button
        v-for="option in filters"
        :key="option.value"
        type="button"
        class="min-h-11 rounded-full border px-4 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        :class="activeFilter === option.value
          ? 'border-navy bg-navy text-white'
          : 'border-line-strong bg-surface text-ink-secondary hover:bg-sunken'"
        :aria-pressed="activeFilter === option.value"
        @click="activeFilter = option.value"
      >
        {{ option.label }}
      </button>
    </div>

    <div v-if="isLoading" class="space-y-4" role="status">
      <span class="sr-only">Loading updates…</span>
      <AppSkeleton v-for="index in 3" :key="index" height="7rem" />
    </div>

    <div v-else-if="visibleAnnouncements.length" class="space-y-4">
      <article
        v-for="a in visibleAnnouncements"
        :key="a.announcement_id"
        class="relative overflow-hidden rounded-xl border border-line bg-surface shadow-card"
      >
        <span
          class="absolute inset-x-0 top-0 h-0.5"
          :class="urgencyOf(a) === 'emergency' ? 'bg-danger' : urgencyOf(a) === 'advisory' ? 'bg-ochre' : 'bg-ink'"
          aria-hidden="true"
        />

        <div v-if="a.image || a.image_url" class="overflow-hidden border-b border-line bg-sunken">
          <ImageWithFallback :src="a.image || a.image_url" :alt="`${a.title} image`" img-class="h-48 w-full object-cover" fallback-class="h-48 w-full" />
        </div>

        <div class="px-5 py-4 sm:px-6 sm:py-5">
          <div class="flex flex-wrap items-center gap-2">
            <UrgencyChip :urgency="urgencyOf(a)" />
            <AppBadge v-if="!a.barangay" tone="info">All Barangays</AppBadge>
            <time v-if="a.created_at" :datetime="a.created_at" class="text-sm text-ink-faint">{{ formatDate(a.created_at) }}</time>
          </div>

          <h2 class="mt-2 text-xl font-semibold leading-snug tracking-tight text-ink">{{ a.title }}</h2>
          <p class="mt-2 whitespace-pre-line text-[15px] leading-relaxed text-ink-secondary">{{ a.body }}</p>
        </div>
      </article>
    </div>

    <AppEmptyState
      v-else
      :title="activeFilter === 'all' ? 'No updates yet' : 'Nothing in this category'"
      :description="activeFilter === 'all'
        ? 'Published community advisories and updates will appear here.'
        : 'Try another filter to see the rest of the barangay updates.'"
    >
      <template #icon>
        <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 11v2a2 2 0 0 0 2 2h2l5 4V5l-5 4H6a2 2 0 0 0-2 2Zm11.5-3.5a5 5 0 0 1 0 9" />
        </svg>
      </template>
    </AppEmptyState>
  </div>

  <!-- Staff: unchanged layout -->
  <div v-else class="min-w-0 space-y-6 pb-6">
    <AppPageHeader title="Community announcements" description="Official emergency advisories, disaster preparedness alerts, and barangay updates." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Announcements' }]">
      <template #actions>
        <AppButton
          v-if="canManageAnnouncements"
          to="/announcements/new"
          size="sm"
        >
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>New Announcement</span>
        </AppButton>
      </template>
    </AppPageHeader>

    <!-- Loading State -->
    <div v-if="isLoading" class="space-y-4" role="status" aria-label="Loading announcements">
      <AppSkeleton v-for="index in 3" :key="index" height="8rem" />
    </div>

    <!-- Empty State -->
    <AppEmptyState v-else-if="announcements.length === 0" title="No announcements posted" description="Published community advisories and updates will appear here." />

    <!-- Announcements Feed -->
    <div v-else class="space-y-4">
      <article
        v-for="a in announcements"
        :key="a.announcement_id"
        class="overflow-hidden rounded-2xl border border-line/80 bg-surface p-5 sm:p-6 shadow-card transition-all duration-200 hover:border-line-strong hover:shadow-card-hover"
      >
        <!-- Optional Image Cover -->
        <div v-if="a.image || a.image_url" class="-mx-5 -mt-5 sm:-mx-6 sm:-mt-6 mb-4 overflow-hidden border-b border-line bg-sunken">
          <ImageWithFallback :src="a.image || a.image_url" :alt="`${a.title} image`" img-class="h-56 w-full object-cover" fallback-class="h-56 w-full" />
        </div>

        <!-- Title & Category Badges -->
        <div class="flex items-start justify-between gap-3 flex-wrap">
          <h2 class="min-w-0 break-words text-base font-bold text-ink sm:text-lg">{{ a.title }}</h2>
          <div class="flex items-center gap-1.5 flex-wrap">
            <AppBadge v-if="!a.barangay" tone="info">
              All Barangays
            </AppBadge>
            <AppBadge v-if="!a.is_public" tone="neutral">
              Internal Only
            </AppBadge>
            <AppBadge
              v-for="cat in a.categories"
              :key="cat.announcement_category_id"
              :tone="categoryTone(cat.category)"
            >
              {{ cat.category }}
            </AppBadge>
          </div>
        </div>

        <!-- Message Body -->
        <p class="mt-3 whitespace-pre-line text-sm leading-relaxed text-ink-secondary">{{ a.body }}</p>

        <!-- Footer / Metadata & Actions -->
        <div class="mt-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-t border-line pt-3 text-xs text-ink-faint sm:flex-nowrap sm:gap-y-0">
          <span class="flex items-center gap-1.5 font-medium">
            <svg class="h-3.5 w-3.5 text-ink-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
            </svg>
            <span>Posted {{ formatDate(a.created_at) }}</span>
          </span>

          <div v-if="canManageAnnouncement(a)" class="flex items-center gap-3">
            <AppButton
              :to="{ name: 'announcement-edit', params: { id: a.announcement_id } }"
              variant="ghost"
              size="sm"
            >
              Edit
            </AppButton>
            <AppButton
              v-if="canArchiveAnnouncements"
              variant="danger"
              size="sm"
              @click="handleArchive(a.announcement_id)"
            >
              Archive
            </AppButton>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import * as announcementsApi from '@/services/announcementsApi'
import { listResults } from '@/services/api'
import { confirmAction } from '@/services/confirm'
import ImageWithFallback from '@/components/ImageWithFallback.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import UrgencyChip from '@/components/resident/UrgencyChip.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import { urgencyOf } from '@/services/announcementUrgency'

const authStore = useAuthStore()
const announcements = ref([])
const isLoading = ref(true)
const activeFilter = ref('all')

const isResident = computed(() => authStore.user?.role === 'Resident')
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')
const canManageAnnouncements = computed(() => ['Barangay Secretary', 'MDRRMO Officer', 'BDRRMC Chairperson'].includes(authStore.user?.role))
// MDRRMO can manage only announcements they posted; barangay staff can manage
// announcements assigned to their barangay. The API enforces the same rule.
function canManageAnnouncement(announcement) {
  if (!canManageAnnouncements.value) return false
  if (isMdrrmo.value) {
    return Boolean(authStore.user?.user_id)
      && String(announcement.posted_by) === String(authStore.user.user_id)
  }
  return Boolean(announcement.barangay)
}
// Archiving stays with the Secretary/MDRRMO; the Chairperson can publish and edit.
const canArchiveAnnouncements = computed(() => ['Barangay Secretary', 'MDRRMO Officer'].includes(authStore.user?.role))

const filters = [
  { value: 'all', label: 'All' },
  { value: 'emergency', label: 'Emergencies' },
  { value: 'advisory', label: 'Advisories' },
]

// Client-side only: filters the already-fetched feed, no extra API calls.
const visibleAnnouncements = computed(() => {
  if (activeFilter.value === 'all') return announcements.value
  return announcements.value.filter((announcement) => urgencyOf(announcement) === activeFilter.value)
})

function categoryTone(category) {
  if (category === 'Emergency') return 'danger'
  if (category === 'Alert' || category === 'Advisory') return 'ochre'
  if (category === 'Informational') return 'info'
  return 'neutral'
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  return new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(new Date(dateStr))
}

async function loadAnnouncements() {
  isLoading.value = true
  try {
    const response = await announcementsApi.listAnnouncements({ page_size: 200 })
    announcements.value = listResults(response)
  } finally {
    isLoading.value = false
  }
}

onMounted(loadAnnouncements)

async function handleArchive(id) {
  const confirmed = await confirmAction({
    title: 'Archive announcement?',
    message: 'This announcement will move to Archives and can be restored later.',
    confirmLabel: 'Archive',
  })
  if (!confirmed) return
  await announcementsApi.archiveAnnouncement(id)
  await loadAnnouncements()
}
</script>
