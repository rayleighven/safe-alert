<template>
  <div class="min-w-0 space-y-5 pb-6">
    <nav class="flex flex-wrap items-center gap-2 text-sm font-medium text-ink-muted" aria-label="Breadcrumb">
      <router-link :to="{ name: 'dashboard' }" class="rounded-sm transition-colors hover:text-navy">SAFE-ALERT</router-link>
      <span class="text-line-strong" aria-hidden="true">/</span>
      <router-link :to="{ name: 'announcements' }" class="rounded-sm transition-colors hover:text-navy">
        {{ isResident ? 'Updates' : 'Announcements' }}
      </router-link>
      <span class="text-line-strong" aria-hidden="true">/</span>
      <span class="truncate text-ink">{{ announcement?.title || 'Details' }}</span>
    </nav>

    <div>
      <router-link
        :to="{ name: 'announcements' }"
        class="inline-flex min-h-10 items-center gap-1.5 rounded-md px-2 text-sm font-semibold text-navy transition-colors hover:bg-navy-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
      >
        <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M10.5 19.5 3 12m0 0 7.5-7.5M3 12h18" />
        </svg>
        <span>{{ isResident ? 'Back to updates' : 'Back to announcements' }}</span>
      </router-link>
    </div>

    <AppAlert v-if="loadError" tone="danger" role="alert">{{ loadError }}</AppAlert>
    <AppAlert v-if="readError" tone="danger" role="alert">{{ readError }}</AppAlert>

    <div v-if="isLoading" class="space-y-4" role="status">
      <span class="sr-only">Loading announcement…</span>
      <AppSkeleton height="16rem" />
    </div>

    <article
      v-else-if="announcement"
      class="relative overflow-hidden rounded-2xl border border-line bg-surface shadow-card"
    >
      <span
        v-if="isResident"
        class="absolute inset-x-0 top-0 h-1"
        :class="urgencyOf(announcement) === 'emergency' ? 'bg-danger' : urgencyOf(announcement) === 'advisory' ? 'bg-ochre' : 'bg-ink'"
        aria-hidden="true"
      />

      <div v-if="announcement.image || announcement.image_url" class="overflow-hidden border-b border-line bg-sunken">
        <ImageWithFallback
          :src="announcement.image || announcement.image_url"
          :alt="`${announcement.title} image`"
          img-class="max-h-96 w-full object-cover"
          fallback-class="h-56 w-full"
        />
      </div>

      <div class="space-y-5 p-5 sm:p-8">
        <header class="space-y-3">
          <div class="flex flex-wrap items-center gap-2">
            <UrgencyChip v-if="isResident" :urgency="urgencyOf(announcement)" />
            <AppBadge v-if="!announcement.barangay" tone="info">All Barangays</AppBadge>
            <AppBadge v-if="!isResident && !announcement.is_public" tone="neutral">Internal Only</AppBadge>
            <template v-if="!isResident">
              <AppBadge
                v-for="cat in announcement.categories"
                :key="cat.announcement_category_id"
                :tone="categoryTone(cat.category)"
              >
                {{ cat.category }}
              </AppBadge>
            </template>
            <AppBadge v-if="announcement.is_read" tone="ok">Read</AppBadge>
            <AppBadge v-else tone="ochre">Unread</AppBadge>
          </div>

          <h1 class="break-words text-2xl font-bold leading-snug tracking-tight text-ink sm:text-[1.75rem]">
            {{ announcement.title }}
          </h1>

          <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-faint">
            <span v-if="announcement.created_at" class="inline-flex items-center gap-1.5">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
              </svg>
              <time :datetime="announcement.created_at">Posted {{ formatDate(announcement.created_at) }}</time>
            </span>
            <span v-if="announcement.expires_at" class="inline-flex items-center gap-1.5">
              <time :datetime="announcement.expires_at">Valid until {{ formatDate(announcement.expires_at) }}</time>
            </span>
          </div>
        </header>

        <div class="border-t border-line pt-5">
          <p class="whitespace-pre-line text-[15px] leading-relaxed text-ink-secondary sm:text-base">
            {{ announcement.body }}
          </p>
        </div>

        <footer
          v-if="canManageAnnouncement(announcement)"
          class="flex flex-wrap items-center justify-end gap-3 border-t border-line pt-4"
        >
          <AppButton
            :to="{ name: 'announcement-edit', params: { id: announcement.announcement_id } }"
            variant="secondary"
            size="sm"
          >
            Edit
          </AppButton>
          <AppButton
            v-if="canArchiveAnnouncements"
            variant="danger"
            size="sm"
            @click="handleArchive"
          >
            Archive
          </AppButton>
        </footer>
      </div>
    </article>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useAnnouncementsStore } from '@/stores/announcements'
import * as announcementsApi from '@/services/announcementsApi'
import { confirmAction } from '@/services/confirm'
import { urgencyOf } from '@/services/announcementUrgency'
import ImageWithFallback from '@/components/ImageWithFallback.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import UrgencyChip from '@/components/resident/UrgencyChip.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const announcementsStore = useAnnouncementsStore()

const announcement = ref(null)
const isLoading = ref(true)
const loadError = ref('')
const readError = ref('')

const isResident = computed(() => authStore.user?.role === 'Resident')
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')
const canManageAnnouncements = computed(() => ['Barangay Secretary', 'MDRRMO Officer', 'BDRRMC Chairperson'].includes(authStore.user?.role))
const canArchiveAnnouncements = computed(() => ['Barangay Secretary', 'MDRRMO Officer'].includes(authStore.user?.role))

function canManageAnnouncement(record) {
  if (!record || !canManageAnnouncements.value) return false
  if (isMdrrmo.value) {
    return Boolean(authStore.user?.user_id)
      && String(record.posted_by) === String(authStore.user.user_id)
  }
  return Boolean(record.barangay)
}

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

async function loadAnnouncement(id) {
  if (!id) return
  isLoading.value = true
  loadError.value = ''
  readError.value = ''
  try {
    const response = await announcementsApi.getAnnouncement(id)
    announcement.value = response.data

    // Only mark as read when the user explicitly opens this detail view.
    if (announcement.value && !announcement.value.is_read) {
      try {
        await announcementsStore.markRead(id)
        announcement.value = { ...announcement.value, is_read: true }
      } catch {
        readError.value = 'Could not update the read status for this announcement. Please refresh and try again.'
      }
    } else {
      await announcementsStore.refreshUnreadCount()
    }
  } catch (error) {
    announcement.value = null
    if (error?.response?.status === 404) {
      loadError.value = 'This announcement could not be found or is no longer available.'
    } else {
      loadError.value = 'Could not load this announcement. Please try again.'
    }
  } finally {
    isLoading.value = false
  }
}

async function handleArchive() {
  if (!announcement.value) return
  const confirmed = await confirmAction({
    title: 'Archive announcement?',
    message: 'This announcement will move to Archives and can be restored later.',
    confirmLabel: 'Archive',
  })
  if (!confirmed) return
  await announcementsApi.archiveAnnouncement(announcement.value.announcement_id)
  await announcementsStore.refreshUnreadCount()
  router.push({ name: 'announcements' })
}

watch(() => route.params.id, (id) => {
  loadAnnouncement(id)
}, { immediate: true })
</script>
