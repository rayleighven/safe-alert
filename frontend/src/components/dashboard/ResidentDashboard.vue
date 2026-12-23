<template>
  <div class="space-y-5 pb-2">
    <!-- Hero -->
    <section class="relative isolate overflow-hidden rounded-xl bg-navy text-white">
      <img
        :src="communityImage"
        alt="Baclayon Church in Baclayon, Bohol"
        class="absolute inset-y-0 right-0 -z-20 h-full w-full object-cover object-center sm:w-[56%]"
      />
      <div class="absolute inset-0 -z-10 bg-gradient-to-r from-navy via-navy/95 to-navy/75 sm:to-navy/45" />
      <span class="absolute inset-x-0 top-0 h-0.5 bg-ochre" aria-hidden="true" />

      <div class="max-w-xl px-5 py-7 sm:px-7 sm:py-9">
        <p class="inline-flex items-center gap-2 rounded-full border border-white/25 bg-surface/10 px-3 py-1 text-xs font-semibold tracking-wide text-ink-inverse">
          <span class="h-1.5 w-1.5 rounded-full bg-ochre" aria-hidden="true" />
          {{ locationLabel }}
        </p>
        <h1 class="mt-4 text-[1.75rem] font-semibold leading-tight tracking-tight sm:text-[2rem]">
          Stay informed.<br class="hidden sm:block" /> Stay ready together.
        </h1>
        <p class="mt-2 max-w-md text-[15px] leading-relaxed text-ink-inverse-muted">
          Your household details, community announcements, and evacuation information in one place.
        </p>
        <router-link
          to="/announcements"
          class="mt-5 inline-flex min-h-12 items-center gap-2 rounded-lg bg-ochre px-5 text-[15px] font-semibold text-white transition-colors hover:bg-ochre-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        >
          Latest announcements
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14m-6-6 6 6-6 6" />
          </svg>
        </router-link>
      </div>
    </section>

    <AppAlert v-if="loadWarning" tone="ochre" role="status">{{ loadWarning }}</AppAlert>

    <div class="grid gap-5 lg:grid-cols-2">
      <!-- Household -->
      <ResidentCard
        kicker="Your household"
        :title="householdTitle"
        :description="householdDescription"
        to="/households"
        action-label="Open"
      >
        <p v-if="isLoading" class="text-[15px] text-ink-muted" role="status">Loading your household information…</p>

        <template v-else-if="households.length">
          <ul class="divide-y divide-line">
            <MemberRow
              v-for="member in activeMembers"
              :key="member.member_id"
              :name="member.full_name"
              :meta="memberMeta(member)"
            />
          </ul>

          <p v-if="membersLoading" class="pt-3 text-sm text-ink-muted" role="status">Loading household members…</p>
          <p v-else-if="membersError" class="mt-3 flex flex-wrap items-center gap-3 rounded-lg border border-ochre-line bg-ochre-soft px-3.5 py-2.5 text-sm text-ochre-strong" role="status">
            <span>{{ membersError }}</span>
            <button type="button" class="min-h-10 rounded-md px-2 font-semibold underline underline-offset-2" @click="loadHouseholdMembers">Try again</button>
          </p>
          <p v-else-if="!activeMembers.length" class="rounded-lg bg-sunken px-3.5 py-3 text-sm text-ink-muted">
            No household members have been recorded yet.
          </p>
        </template>

        <p v-else class="text-[15px] leading-relaxed text-ink-muted">
          No household record is linked to this account yet. Contact your barangay office for help.
        </p>
      </ResidentCard>

      <!-- Safe places -->
      <ResidentCard
        kicker="Safe places near you"
        title="Evacuation centers"
        description="Open shelters in your barangay."
        to="/evacuation-centers"
        action-label="All centers"
      >
        <p v-if="isLoading" class="text-[15px] text-ink-muted" role="status">Loading evacuation centers…</p>
        <ul v-else-if="activeCenters.length" class="divide-y divide-line">
          <li v-for="center in activeCenters.slice(0, 3)" :key="center.center_id" class="py-3 first:pt-0 last:pb-0">
            <router-link
              :to="{ name: 'evacuation-center-detail', params: { id: center.center_id } }"
              class="block rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            >
              <span class="block text-[15px] font-semibold text-ink">{{ center.name }}</span>
              <span class="mt-0.5 block text-sm text-ink-muted">{{ center.address || 'Address not recorded' }}</span>
              <span v-if="center.capacity" class="mt-1.5 inline-flex items-center gap-1.5 rounded-full border border-ok-line bg-ok-soft px-2.5 py-1 text-xs font-semibold text-ok">
                {{ placesAvailable(center) }} places available
              </span>
            </router-link>
          </li>
        </ul>
        <p v-else class="text-[15px] text-ink-muted">No active evacuation centers are listed.</p>
      </ResidentCard>

      <!-- Latest announcement (non-emergency; emergencies live in the shell banner) -->
      <ResidentCard
        kicker="Latest announcement"
        title="Announcements"
        description="Public announcements and advisories."
        to="/announcements"
        action-label="All announcements"
      >
        <p v-if="isLoading" class="text-[15px] text-ink-muted" role="status">Loading announcements…</p>

        <template v-else-if="latestAnnouncement">
          <UrgencyChip :urgency="urgencyOf(latestAnnouncement)" />
          <p class="mt-2.5 text-[15px] font-semibold leading-snug text-ink">{{ latestAnnouncement.title }}</p>
          <p class="mt-1 line-clamp-3 text-[15px] leading-relaxed text-ink-muted">{{ latestAnnouncement.body }}</p>
          <time v-if="latestAnnouncement.created_at" :datetime="latestAnnouncement.created_at" class="mt-2 block text-sm text-ink-faint">
            {{ formatDate(latestAnnouncement.created_at) }}
          </time>
        </template>

        <p v-else class="text-[15px] text-ink-muted">
          {{ announcements.length ? 'All caught up — no unread announcements.' : 'There are no public announcements right now.' }}
        </p>
      </ResidentCard>

      <!-- Hazard information (kept on Home by request) -->
      <ResidentCard
        kicker="Hazard information"
        title="Maps for your barangay"
        description="Flood, surge and landslide references."
        to="/hazard-maps"
        action-label="View maps"
      >
        <p v-if="isLoading" class="text-[15px] text-ink-muted" role="status">Loading available maps…</p>
        <ul v-else-if="hazardMaps.length" class="divide-y divide-line">
          <li v-for="map in hazardMaps.slice(0, 3)" :key="map.map_id" class="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
            <span class="min-w-0">
              <span class="block truncate text-[15px] font-semibold text-ink">{{ map.map_title }}</span>
              <span class="mt-0.5 block text-sm text-ink-muted">{{ map.hazard_type }} · {{ map.source }}</span>
            </span>
            <router-link
              v-if="map.source === 'Project NOAH' && hasInteractiveLayer(map.hazard_type)"
              :to="{ name: 'hazard-map-interactive', params: { id: map.map_id } }"
              class="inline-flex min-h-11 shrink-0 items-center rounded-lg border border-line-strong px-3 text-sm font-semibold text-navy transition-colors hover:bg-navy-soft"
            >
              Open
            </router-link>
            <a
              v-else-if="map.map_url"
              :href="map.map_url"
              target="_blank"
              rel="noopener noreferrer"
              class="inline-flex min-h-11 shrink-0 items-center rounded-lg border border-line-strong px-3 text-sm font-semibold text-navy transition-colors hover:bg-navy-soft"
            >
              Open
            </a>
          </li>
        </ul>
        <p v-else class="text-[15px] text-ink-muted">No hazard maps are available yet.</p>
      </ResidentCard>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { NOAH_HAZARD_LAYERS } from '@/services/noahHazardLayers'
import { urgencyOf, isUrgentAnnouncement } from '@/services/announcementUrgency'
import communityImage from '@/assets/images/baclayonchurch.jpg'
import * as householdsApi from '@/services/householdsApi'
import AppAlert from '@/components/ui/AppAlert.vue'
import ResidentCard from '@/components/resident/ResidentCard.vue'
import MemberRow from '@/components/resident/MemberRow.vue'
import UrgencyChip from '@/components/resident/UrgencyChip.vue'

const props = defineProps({
  households: { type: Array, default: () => [] },
  centers: { type: Array, default: () => [] },
  announcements: { type: Array, default: () => [] },
  hazardMaps: { type: Array, default: () => [] },
  isLoading: { type: Boolean, default: true },
  loadWarning: { type: String, default: '' },
})

const authStore = useAuthStore()
const householdDetail = ref(null)
const membersLoading = ref(false)
const membersError = ref('')

const locationLabel = computed(() => {
  const barangay = authStore.user?.barangay_name
  return barangay ? `Barangay ${barangay} · Baclayon, Bohol` : 'Baclayon, Bohol'
})

const activeCenters = computed(() => props.centers.filter((center) => center.status === 'Active'))
const activeMembers = computed(() => (householdDetail.value?.members || []).filter((member) => !member.is_archived))

const householdTitle = computed(() => {
  const head = props.households[0]?.head_of_family
  return head ? `Household of ${head}` : 'Your household'
})

const householdDescription = computed(() => {
  const household = props.households[0]
  if (!household) return ''
  const parts = [household.purok, `${household.total_members ?? 0} members`, household.household_number].filter(Boolean)
  return parts.join(' · ')
})

// Emergencies are shown once, in the shell banner. This card carries the newest
// remaining unread update so read messages do not reappear on the dashboard.
const latestAnnouncement = computed(() => {
  const sorted = [...props.announcements].sort(
    (a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0),
  )
  return sorted.find((announcement) => !announcement.is_read && !isUrgentAnnouncement(announcement)) || null
})

function hasInteractiveLayer(type) {
  return Boolean(NOAH_HAZARD_LAYERS[type])
}

function placesAvailable(center) {
  return Math.max(0, Number(center.capacity) - (Number(center.current_occupancy) || 0))
}

function memberMeta(member) {
  const parts = [member.relationship || 'Household member']
  if (member.age !== null && member.age !== undefined) parts.push(`${member.age} years old`)
  if (member.occupation) parts.push(member.occupation)
  return parts.join(' · ')
}

function formatDate(value) {
  return new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeZone: 'Asia/Manila' }).format(new Date(value))
}

async function loadHouseholdMembers() {
  const household = props.households[0]
  if (!household?.household_id) return
  membersLoading.value = true
  membersError.value = ''
  try {
    const response = await householdsApi.getHousehold(household.household_id)
    householdDetail.value = response.data
  } catch {
    householdDetail.value = null
    membersError.value = 'Household members could not be loaded.'
  } finally {
    membersLoading.value = false
  }
}

watch(() => [props.isLoading, props.households[0]?.household_id], ([loading, householdId]) => {
  if (!loading && householdId) loadHouseholdMembers()
}, { immediate: true })
</script>
