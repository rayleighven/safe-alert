<template>
  <div class="space-y-6 pb-8">
    <header class="resident-hero relative isolate overflow-hidden rounded-2xl bg-[#123c43] text-white shadow-sm">
      <img :src="communityImage" alt="Baclayon Church in Baclayon, Bohol" class="absolute inset-y-0 right-0 -z-20 h-full w-full object-cover object-center sm:w-[58%]" />
      <div class="absolute inset-0 -z-10 bg-gradient-to-r from-[#123c43] via-[#123c43]/95 to-[#123c43]/35 sm:via-[#123c43]/90" />
      <div class="absolute inset-x-0 top-0 h-1 bg-[#f6bd60]" />
      <div class="max-w-2xl px-5 py-7 sm:px-8 sm:py-9 lg:px-10 lg:py-11">
        <p class="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/10 px-3 py-1 text-xs font-bold tracking-wide text-emerald-50">
          <span class="h-2 w-2 rounded-full bg-[#f6bd60]" aria-hidden="true" />{{ locationLabel }}
        </p>
        <h1 class="mt-4 max-w-xl text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl">Stay informed.<br class="hidden sm:block" /> Stay ready together.</h1>
        <p class="mt-2 max-w-lg text-sm leading-relaxed text-emerald-50/90 sm:text-base">Your household details, safety updates, and evacuation information in one place.</p>
        <router-link to="/announcements" class="mt-5 inline-flex min-h-11 items-center gap-2 rounded-lg bg-[#f6bd60] px-4 text-sm font-extrabold text-[#24343a] transition hover:bg-[#ffd27e] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
          Latest community updates
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14m-6-6 6 6-6 6" /></svg>
        </router-link>
      </div>
    </header>

    <p v-if="loadWarning" class="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950" role="status">{{ loadWarning }}</p>

    <section v-if="urgentAnnouncement" class="rounded-xl border border-red-300 border-l-4 border-l-red-700 bg-red-50 p-4 shadow-sm sm:p-5" aria-labelledby="resident-alert-title">
      <div class="flex items-start gap-3">
        <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-red-700 text-sm font-extrabold text-white" aria-hidden="true">!</span>
        <div class="min-w-0 flex-1">
          <p class="text-xs font-bold uppercase tracking-wider text-red-800">Emergency update</p>
          <h2 id="resident-alert-title" class="mt-1 text-lg font-extrabold text-red-950">{{ urgentAnnouncement.title }}</h2>
          <p class="mt-1 whitespace-pre-line text-sm leading-relaxed text-red-900">{{ urgentAnnouncement.body }}</p>
          <router-link to="/announcements" class="mt-3 inline-flex min-h-10 items-center font-bold text-red-900 underline decoration-red-400 underline-offset-4">Read all details</router-link>
        </div>
      </div>
    </section>

    <section class="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]" aria-label="Resident safety information">
      <article class="resident-panel border-t-4 border-t-sky-600">
        <div class="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div class="flex items-start gap-3">
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-100 text-sky-800" aria-hidden="true">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" /></svg>
            </span>
            <div><h2 class="text-lg font-bold text-slate-950">My household</h2>
            <p class="mt-1 text-sm text-slate-600">Your household record and preparedness details.</p>
            </div>
          </div>
          <router-link to="/households" class="inline-flex min-h-10 items-center font-bold text-emerald-900 underline decoration-emerald-300 underline-offset-4">Open record</router-link>
        </div>
        <p v-if="isLoading" class="pt-5 text-sm text-slate-600" role="status">Loading your household information…</p>
        <div v-else-if="households.length" class="grid gap-4 pt-4 sm:grid-cols-3">
          <div>
            <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">Household</p>
            <p class="mt-1 text-base font-bold text-slate-900">{{ households[0].household_number || 'On file' }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">Purok</p>
            <p class="mt-1 text-base font-bold text-slate-900">{{ households[0].purok || 'Not recorded' }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">Household members</p>
            <p class="mt-1 text-base font-bold tabular-nums text-slate-900">{{ households[0].total_members ?? '—' }}</p>
          </div>
          <p v-if="households[0].evacuation_priority" class="sm:col-span-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-950">
            Preparedness priority: <strong>{{ households[0].evacuation_priority }}</strong>
          </p>
        </div>
        <p v-else class="pt-5 text-sm text-slate-600">No household record is linked to this account yet. Contact your barangay office for help.</p>

        <div v-if="!isLoading && households.length" class="mt-5 border-t border-slate-100 pt-4">
          <div class="flex flex-wrap items-baseline justify-between gap-2">
            <h3 class="text-sm font-bold text-slate-900">Household members</h3>
            <span v-if="activeMembers.length" class="text-xs font-medium text-slate-500">{{ activeMembers.length }} listed</span>
          </div>
          <p v-if="membersLoading" class="mt-3 text-sm text-slate-600" role="status">Loading household members…</p>
          <div v-else-if="membersError" class="mt-3 flex flex-wrap items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-950" role="status">
            <span>{{ membersError }}</span>
            <button type="button" class="min-h-10 rounded-md px-2 font-bold underline underline-offset-2" @click="loadHouseholdMembers">Try again</button>
          </div>
          <ul v-else-if="activeMembers.length" class="mt-3 grid gap-2 sm:grid-cols-2">
            <li v-for="member in activeMembers" :key="member.member_id" class="flex min-w-0 items-center gap-3 rounded-lg bg-sky-50/80 px-3 py-2.5">
              <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-sky-100 text-sm font-extrabold text-sky-900" aria-hidden="true">{{ memberInitials(member.full_name) }}</span>
              <span class="min-w-0">
                <span class="block truncate text-sm font-bold text-slate-900">{{ member.full_name }}</span>
                <span class="mt-0.5 block truncate text-xs text-slate-600">{{ member.relationship || 'Household member' }}<span v-if="member.age !== null && member.age !== undefined"> · {{ member.age }} years old</span></span>
              </span>
            </li>
          </ul>
          <p v-else class="mt-3 rounded-lg bg-slate-50 px-3 py-3 text-sm text-slate-600">No household members have been recorded yet.</p>
        </div>
      </article>

      <article class="resident-panel border-t-4 border-t-amber-500">
        <div class="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div class="flex items-start gap-3">
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-100 text-amber-800" aria-hidden="true">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" /></svg>
            </span>
            <div>
            <h2 class="text-lg font-bold text-slate-950">Hazard information</h2>
            <p class="mt-1 text-sm text-slate-600">Maps available for your barangay.</p>
            </div>
          </div>
          <router-link to="/hazard-maps" class="inline-flex min-h-10 items-center font-bold text-emerald-900 underline decoration-emerald-300 underline-offset-4">View maps</router-link>
        </div>
        <p v-if="isLoading" class="pt-5 text-sm text-slate-600" role="status">Loading available maps…</p>
        <ul v-else-if="hazardMaps.length" class="divide-y divide-slate-100">
          <li v-for="map in hazardMaps.slice(0, 3)" :key="map.map_id" class="flex items-center justify-between gap-3 py-3 last:pb-0">
            <span class="min-w-0">
              <span class="block truncate text-sm font-bold text-slate-900">{{ map.map_title }}</span>
              <span class="mt-0.5 block text-xs text-slate-500">{{ map.hazard_type }} · {{ map.source }}</span>
            </span>
            <router-link v-if="map.source === 'Project NOAH' && hasInteractiveLayer(map.hazard_type)" :to="{ name: 'hazard-map-interactive', params: { id: map.map_id } }" class="min-h-10 shrink-0 rounded-lg border border-emerald-200 px-3 py-2 text-xs font-bold text-emerald-950 hover:bg-emerald-50">Open map</router-link>
            <a v-else-if="map.map_url" :href="map.map_url" target="_blank" rel="noopener noreferrer" class="min-h-10 shrink-0 rounded-lg border border-emerald-200 px-3 py-2 text-xs font-bold text-emerald-950 hover:bg-emerald-50">Open map</a>
          </li>
        </ul>
        <p v-else class="pt-5 text-sm text-slate-600">No hazard maps are available yet.</p>
      </article>
    </section>

    <section class="grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
      <article class="resident-panel border-t-4 border-t-teal-600">
        <div class="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div class="flex items-start gap-3">
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-teal-100 text-teal-800" aria-hidden="true">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" /></svg>
            </span>
            <div>
            <h2 class="text-lg font-bold text-slate-950">Evacuation centers</h2>
            <p class="mt-1 text-sm text-slate-600">Active locations in your community.</p>
            </div>
          </div>
          <router-link to="/evacuation-centers" class="inline-flex min-h-10 items-center font-bold text-emerald-900 underline decoration-emerald-300 underline-offset-4">All centers</router-link>
        </div>
        <p v-if="isLoading" class="pt-5 text-sm text-slate-600" role="status">Loading evacuation centers…</p>
        <ul v-else-if="activeCenters.length" class="divide-y divide-slate-100">
          <li v-for="center in activeCenters.slice(0, 3)" :key="center.center_id" class="py-3 last:pb-0">
            <router-link :to="{ name: 'evacuation-center-detail', params: { id: center.center_id } }" class="block rounded-md focus-visible:outline-2 focus-visible:outline-emerald-700">
              <span class="block text-sm font-bold text-slate-900">{{ center.name }}</span>
              <span class="mt-0.5 block text-xs text-slate-600">{{ center.address || 'Address not recorded' }}</span>
              <span v-if="center.capacity" class="mt-1 block text-xs font-semibold text-emerald-900">{{ Math.max(0, Number(center.capacity) - (Number(center.current_occupancy) || 0)) }} of {{ center.capacity }} places available</span>
            </router-link>
          </li>
        </ul>
        <p v-else class="pt-5 text-sm text-slate-600">No active evacuation centers are listed.</p>
      </article>

      <article class="resident-panel border-t-4 border-t-orange-500">
        <div class="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div class="flex items-start gap-3">
            <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-orange-100 text-orange-800" aria-hidden="true">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M4 11v2a2 2 0 0 0 2 2h2l5 4V5l-5 4H6a2 2 0 0 0-2 2Zm11.5-3.5a5 5 0 0 1 0 9" /></svg>
            </span>
            <div>
            <h2 class="text-lg font-bold text-slate-950">Community updates</h2>
            <p class="mt-1 text-sm text-slate-600">Public announcements and advisories.</p>
            </div>
          </div>
          <router-link to="/announcements" class="inline-flex min-h-10 items-center font-bold text-emerald-900 underline decoration-emerald-300 underline-offset-4">All updates</router-link>
        </div>
        <p v-if="isLoading" class="pt-5 text-sm text-slate-600" role="status">Loading community updates…</p>
        <ul v-else-if="announcements.length" class="divide-y divide-slate-100">
          <li v-for="item in announcements.slice(0, 4)" :key="item.announcement_id" class="py-3 last:pb-0">
            <router-link :to="{ name: 'announcements' }" class="block rounded-md focus-visible:outline-2 focus-visible:outline-emerald-700">
              <span class="block text-sm font-bold text-slate-900">{{ item.title }}</span>
              <span class="mt-1 line-clamp-2 block text-sm leading-relaxed text-slate-600">{{ item.body }}</span>
              <time v-if="item.created_at" :datetime="item.created_at" class="mt-1 block text-xs text-slate-500">{{ formatDate(item.created_at) }}</time>
            </router-link>
          </li>
        </ul>
        <p v-else class="pt-5 text-sm text-slate-600">There are no public updates to show.</p>
      </article>
    </section>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { NOAH_HAZARD_LAYERS } from '@/services/noahHazardLayers'
import communityImage from '@/assets/images/baclayonchurch.jpg'
import * as householdsApi from '@/services/householdsApi'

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
const urgentAnnouncement = computed(() => props.announcements.find((announcement) => {
  const isUrgent = (announcement.categories || []).some((category) => ['Emergency', 'Alert'].includes(category.category))
  return isUrgent && (!announcement.expires_at || new Date(announcement.expires_at) > new Date())
}) || null)

function hasInteractiveLayer(type) {
  return Boolean(NOAH_HAZARD_LAYERS[type])
}

function formatDate(value) {
  return new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeZone: 'Asia/Manila' }).format(new Date(value))
}

function memberInitials(name) {
  return String(name || '?').trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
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

<style scoped>
.resident-panel {
  @apply min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6;
}
</style>
