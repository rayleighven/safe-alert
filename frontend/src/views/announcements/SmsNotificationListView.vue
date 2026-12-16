<template>
  <div class="min-w-0 space-y-6 pb-6">
    <!-- Breadcrumb & Header -->
    <header class="space-y-3">
      <nav class="flex items-center gap-2 text-xs font-semibold text-slate-500" aria-label="Breadcrumb">
        <router-link :to="{ name: 'dashboard' }" class="transition-colors hover:text-blue-600">SAFE-ALERT</router-link>
        <span class="text-slate-300" aria-hidden="true">/</span>
        <span class="text-slate-800">SMS Broadcasts</span>
      </nav>

      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">SMS Broadcasts</h1>
          <p class="mt-1 text-sm font-medium text-slate-500">
            Send emergency SMS to households, and review carrier delivery logs.
          </p>
        </div>
        <button
          v-if="canSendSms"
          type="button"
          class="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-all hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          @click="toggleForm"
        >
          <svg v-if="!showForm" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>{{ showForm ? 'Cancel' : 'New Broadcast' }}</span>
        </button>
      </div>
    </header>

    <!-- Dry Run / Simulation Mode Notice -->
    <div class="flex items-start gap-3 rounded-2xl border border-amber-200/80 bg-amber-50/70 p-4 text-sm text-amber-900 shadow-xs">
      <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-amber-100 text-amber-800">
        <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="m11.25 11.25.041-.02a.75.75 0 0 1 1.063.852l-.708 2.836a.75.75 0 0 0 1.063.853l.041-.021M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9-3.75h.008v.008H12V8.25Z" />
        </svg>
      </span>
      <div class="leading-relaxed">
        <strong class="font-bold">Gateway Notice:</strong> The SMS gateway may operate in dry-run simulation mode without live carrier credentials. Broadcasts will then show as <strong>Simulated</strong> in the delivery audit log below without charging airtime.
      </div>
    </div>

    <!-- Send Form (any barangay official) -->
    <form
      v-if="showForm && canSendSms"
      class="space-y-4 rounded-2xl border border-blue-200/90 bg-white p-5 sm:p-6 shadow-card"
      @submit.prevent="handleSend"
    >
      <div class="border-b border-slate-100 pb-3">
        <h2 class="text-base font-bold text-slate-900">Send Emergency Broadcast</h2>
        <p class="mt-0.5 text-xs text-slate-500">
          This is sent immediately to the selected households — there is no approval step, and a
          sent message cannot be recalled.
        </p>
      </div>

      <div>
        <label for="sms-subject" class="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">Subject</label>
        <select
          id="sms-subject"
          v-model="selectedSubject"
          required
          @change="handleSubjectSelection"
          class="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs sm:text-sm font-medium text-slate-800 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        >
          <option value="" disabled>Select a subject</option>
          <option v-for="subject in subjectOptions" :key="subject" :value="subject">{{ subject }}</option>
          <option value="Other">Other</option>
        </select>
        <input
          v-if="selectedSubject === 'Other'"
          id="sms-custom-subject"
          v-model="form.subject"
          type="text"
          required
          maxlength="255"
          class="mt-2 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs sm:text-sm font-medium text-slate-800 placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
          placeholder="Enter a subject"
          aria-label="Custom SMS subject"
        />
      </div>

      <div>
        <div class="flex items-center justify-between mb-1">
          <label for="sms-body" class="block text-xs font-bold uppercase tracking-wider text-slate-700">Message Body</label>
          <span class="text-[11px] font-semibold text-slate-400 tabular-nums">{{ form.message_body.length }} / 480</span>
        </div>
        <textarea
          id="sms-body"
          v-model="form.message_body"
          required
          rows="3"
          maxlength="480"
          placeholder="Enter clear, concise emergency instructions for residents..."
          class="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs sm:text-sm font-medium text-slate-800 placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
      </div>

      <div>
        <label for="sms-recipients" class="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">Target Recipients</label>
        <select
          id="sms-recipients"
          v-model="form.recipient_type"
          required
          class="w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs sm:text-sm font-semibold text-slate-700 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        >
          <option value="All">All households in Barangay</option>
          <option value="High Priority">High vulnerability households only</option>
          <option value="Medium">Moderate vulnerability households</option>
          <option value="Low">Low vulnerability households</option>
          <option value="Custom">Choose specific households</option>
        </select>
      </div>

      <div v-if="form.recipient_type === 'Custom'">
        <label for="sms-household-filter" class="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
          Households ({{ form.household_ids.length }} selected)
        </label>
        <input
          id="sms-household-filter"
          v-model="householdFilter"
          type="search"
          placeholder="Filter by household #, head of family, or purok..."
          class="mb-2 w-full rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs font-medium text-slate-800 placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
        <select
          v-model="form.household_ids"
          multiple
          class="h-40 w-full rounded-xl border border-slate-300 px-3 py-2 text-xs focus:border-blue-500 focus:outline-none"
        >
          <option v-for="household in filteredHouseholds" :key="household.household_id" :value="household.household_id">
            {{ household.household_number }} — {{ household.head_of_family }} ({{ household.purok }})
          </option>
        </select>
        <p class="mt-1 text-[11px] text-slate-500">
          Households without a contact number cannot receive the text and are not counted.
        </p>
      </div>

      <p v-if="formError" class="rounded-xl bg-red-50 p-3 text-xs font-medium text-red-700" role="alert">
        {{ formError }}
      </p>

      <div class="flex justify-end gap-2.5 pt-2">
        <button
          type="button"
          class="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
          @click="showForm = false"
        >
          Cancel
        </button>
        <button
          type="submit"
          :disabled="isSending"
          class="rounded-xl bg-blue-600 px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 disabled:bg-blue-300"
        >
          {{ isSending ? 'Sending…' : 'Send Broadcast Now' }}
        </button>
      </div>
    </form>

    <!-- Action Feedback Toast -->
    <p
      v-if="actionMessage"
      :class="actionSuccess ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-red-50 text-red-800 border-red-200'"
      class="rounded-xl border p-3.5 text-xs font-semibold"
      role="status"
    >
      {{ actionMessage }}
    </p>

    <!-- Loading State -->
    <div v-if="isLoading" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="inline-flex h-10 w-10 animate-spin items-center justify-center rounded-full border-2 border-blue-600 border-t-transparent text-blue-600" />
      <p class="mt-4 text-xs font-semibold uppercase tracking-wider text-slate-400">Loading broadcasts...</p>
    </div>

    <!-- Empty State -->
    <div v-else-if="notifications.length === 0" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
        <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path stroke-linecap="round" stroke-linejoin="round" d="M21 11.5a8.4 8.4 0 0 1-9 8.5 9.7 9.7 0 0 1-4.2-1L3 20l1.1-4A8.4 8.4 0 0 1 3 11.5 8.5 8.5 0 0 1 12 3a8.5 8.5 0 0 1 9 8.5Z" />
        </svg>
      </div>
      <h3 class="mt-4 text-sm font-bold text-slate-800">No broadcasts recorded</h3>
      <p class="mt-1 text-xs text-slate-500">Sent SMS broadcasts will be listed here with their delivery logs.</p>
    </div>

    <!-- Broadcasts Feed -->
    <div v-else class="space-y-4">
      <article
        v-for="n in notifications"
        :key="n.sms_id"
        class="overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 sm:p-6 shadow-card transition-all duration-200 hover:border-slate-300 hover:shadow-card-hover"
      >
        <!-- Header & Status Pill -->
        <div class="flex items-start justify-between gap-3 flex-wrap">
          <div class="min-w-0">
            <h2 class="break-words text-base font-bold text-slate-900">{{ n.subject }}</h2>
            <p class="mt-0.5 text-xs text-slate-400 font-medium">
              Target: <span class="text-slate-600 font-semibold">{{ n.recipient_type }}</span>
              · {{ n.sent_at ? 'Sent' : 'Created' }} {{ formatDate(n.sent_at || n.created_at) }}
              <template v-if="n.sent_by"> by <span class="text-slate-600 font-semibold">{{ n.sent_by }}</span></template>
            </p>
          </div>
          <span :class="statusBadgeClass(n.status)" class="inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold">
            {{ n.status }}
          </span>
        </div>

        <!-- Message Preview -->
        <p class="mt-3 whitespace-pre-line rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 font-mono text-sm leading-relaxed text-slate-700">
          {{ n.message_body }}
        </p>

        <!-- Sent Counts Summary -->
        <div class="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-medium tabular-nums text-slate-500">
          <span class="text-emerald-700 font-bold">{{ n.sent_count }} delivered</span>
          <span>·</span>
          <span class="text-red-700 font-bold">{{ n.failed_count }} failed</span>
          <span>·</span>
          <span>{{ n.total_recipients }} total recipients</span>
        </div>

        <!-- Delivery Log Drawer/Accordion (logs load on demand from the detail endpoint) -->
        <div v-if="n.total_recipients > 0" class="mt-4 border-t border-slate-100 pt-3">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 text-xs font-bold text-blue-600 hover:text-blue-800 transition-colors"
            @click="toggleLogs(n.sms_id)"
          >
            <span>{{ expandedLogs[n.sms_id] ? 'Hide' : 'View' }} delivery audit log ({{ n.logs?.length ?? n.total_recipients }} records)</span>
            <svg class="h-3.5 w-3.5 transition-transform" :class="{ 'rotate-180': expandedLogs[n.sms_id] }" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
            </svg>
          </button>

          <div v-if="expandedLogs[n.sms_id]" class="sa-table-scroll mt-3 overflow-x-auto rounded-xl border border-slate-100">
            <p v-if="!n.logs" class="px-3 py-3 text-xs text-slate-500">Loading delivery log…</p>
            <table v-else class="w-full min-w-[32rem] text-left text-xs md:min-w-0">
              <thead class="border-b border-slate-100 bg-slate-50 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th class="py-2 px-3">Contact Number</th>
                  <th class="py-2 px-3">Status</th>
                  <th class="py-2 px-3">Gateway Feedback</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr v-for="log in n.logs" :key="log.log_id" class="hover:bg-slate-50">
                  <td class="py-2 px-3 font-mono font-medium text-slate-700 tabular-nums">{{ log.contact_number }}</td>
                  <td class="py-2 px-3">
                    <span :class="deliveryBadgeClass(log.delivery_status)" class="inline-flex rounded-full px-2 py-0.5 text-[10px] font-bold">
                      {{ log.delivery_status }}
                    </span>
                  </td>
                  <td class="py-2 px-3 text-slate-500 font-mono text-[11px]">{{ log.gateway_response || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as announcementsApi from '@/services/announcementsApi'
import * as householdsApi from '@/services/householdsApi'
import { listResults } from '@/services/api'
import { confirmAction } from '@/services/confirm'

// Every barangay official account can send; the municipal MDRRMO account and
// residents cannot (the API enforces the same rule). Healthworkers no longer
// have this workspace.
const SMS_SENDER_ROLES = [
  'Barangay Secretary',
  'BDRRMC Chairperson',
  'Barangay Kagawad/Tanod',
]

const authStore = useAuthStore()
const router = useRouter()

const notifications = ref([])
const households = ref([])
const isLoading = ref(true)
const showForm = ref(false)
const isSending = ref(false)
const formError = ref('')
const actionMessage = ref('')
const actionSuccess = ref(false)
const householdFilter = ref('')
const expandedLogs = reactive({})

const role = computed(() => authStore.user?.role)
const canSendSms = computed(() => SMS_SENDER_ROLES.includes(role.value))

const subjectOptions = [
  'Emergency Alert',
  'Evacuation Order',
  'Flood Warning',
  'Severe Weather Warning',
  'Public Safety Advisory',
]
const selectedSubject = ref('')
const form = reactive({ subject: '', message_body: '', recipient_type: 'All', household_ids: [] })

const filteredHouseholds = computed(() => {
  const term = householdFilter.value.trim().toLowerCase()
  if (!term) return households.value
  return households.value.filter((household) => [household.household_number, household.head_of_family, household.purok]
    .some((value) => String(value || '').toLowerCase().includes(term)))
})

function statusBadgeClass(status) {
  if (status === 'Sent') return 'bg-emerald-100 text-emerald-800'
  if (status === 'Partially Sent') return 'bg-amber-100 text-amber-800'
  if (status === 'Failed') return 'bg-red-100 text-red-800'
  return 'bg-slate-100 text-slate-700'
}

function deliveryBadgeClass(status) {
  if (status === 'Delivered') return 'bg-emerald-100 text-emerald-800'
  if (status === 'Simulated') return 'bg-blue-100 text-blue-800'
  if (status === 'Failed') return 'bg-red-100 text-red-800'
  return 'bg-slate-100 text-slate-700'
}

function handleSubjectSelection() {
  form.subject = selectedSubject.value === 'Other' ? '' : selectedSubject.value
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  return new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(new Date(dateStr))
}

async function toggleLogs(smsId) {
  const notification = notifications.value.find((item) => item.sms_id === smsId)
  if (!expandedLogs[smsId] && notification && !notification.logs) {
    try {
      const response = await announcementsApi.getSmsNotification(smsId)
      notification.logs = response.data.logs || []
    } catch {
      notification.logs = []
    }
  }
  expandedLogs[smsId] = !expandedLogs[smsId]
}

function toggleForm() {
  showForm.value = !showForm.value
  formError.value = ''
}

async function loadData() {
  isLoading.value = true
  try {
    const requests = [announcementsApi.listSmsNotifications({ page_size: 50 })]
    // Only senders need the household picker; read-only accounts skip it.
    if (canSendSms.value) requests.push(householdsApi.listHouseholds({ page_size: 200 }))
    const [notificationsRes, householdsRes] = await Promise.all(requests)
    notifications.value = listResults(notificationsRes)
    if (householdsRes) households.value = listResults(householdsRes)
  } finally {
    isLoading.value = false
  }
}

onMounted(() => {
  // SMS broadcasts are not part of the Barangay Healthworker's workspace; the
  // nav entry is hidden for that role, so a direct URL goes back to the dashboard.
  if (role.value === 'Barangay Healthworker') {
    router.replace({ name: 'dashboard' })
    return
  }
  loadData()
})

async function handleSend() {
  const confirmed = await confirmAction({
    title: 'Send this SMS broadcast?',
    message: 'SMS messages cannot be recalled once sent.',
    confirmLabel: 'Send broadcast',
  })
  if (!confirmed) return
  isSending.value = true
  formError.value = ''
  actionMessage.value = ''
  try {
    const payload = {
      subject: form.subject,
      message_body: form.message_body,
      recipient_type: form.recipient_type,
    }
    if (form.recipient_type === 'Custom') payload.household_ids = form.household_ids

    const { data } = await announcementsApi.sendSmsNotification(payload)
    Object.assign(form, { subject: '', message_body: '', recipient_type: 'All', household_ids: [] })
    selectedSubject.value = ''
    householdFilter.value = ''
    showForm.value = false
    await loadData()
    actionSuccess.value = true
    actionMessage.value = data.status === 'Pending' && !data.sent_count
      ? `Broadcast queued for ${data.total_recipients} recipient(s). Delivery will continue in the background.`
      : `Broadcast sent — ${data.sent_count} delivered, ${data.failed_count} failed of ${data.total_recipients} recipient(s).`
  } catch (error) {
    const data = error.response?.data
    formError.value = data
      ? Object.values(data).flat().join(' ')
      : 'Failed to send the broadcast. Check the connection and try again.'
  } finally {
    isSending.value = false
  }
}
</script>
