<template>
  <div class="min-w-0 space-y-6 pb-6">
    <AppPageHeader title="SMS broadcasts" description="Send emergency SMS to households and review carrier delivery logs." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'SMS broadcasts' }]">
      <template #actions>
        <AppButton v-if="canSendSms" @click="toggleForm">
          <svg v-if="!showForm" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>{{ showForm ? 'Cancel' : 'New Broadcast' }}</span>
        </AppButton>
      </template>
    </AppPageHeader>

    <!-- Dry Run / Simulation Mode Notice -->
    <AppAlert tone="ochre" title="Gateway notice" role="status">
      The SMS gateway may operate in dry-run simulation mode without live carrier credentials. Broadcasts will then show as <strong>Simulated</strong> in the delivery audit log below without charging airtime.
    </AppAlert>

    <!-- Send Form (any barangay official) -->
    <AppCard
      as="form"
      v-if="showForm && canSendSms"
      class="space-y-5"
      @submit.prevent="handleSend"
    >
      <div class="border-b border-line pb-3">
        <h2 class="text-base font-bold text-ink">Send Emergency Broadcast</h2>
        <p class="mt-0.5 text-xs text-ink-muted">
          This is sent immediately to the selected households — there is no approval step, and a
          sent message cannot be recalled.
        </p>
      </div>

      <div>
        <AppSelect field-id="sms-subject" v-model="selectedSubject" label="Subject" required @change="handleSubjectSelection">
          <option value="" disabled>Select a subject</option>
          <option v-for="subject in subjectOptions" :key="subject" :value="subject">{{ subject }}</option>
          <option value="Other">Other</option>
        </AppSelect>
        <AppInput
          v-if="selectedSubject === 'Other'"
          v-model="form.subject"
          class="mt-3"
          label="Custom SMS subject"
          type="text"
          required
          maxlength="255"
          placeholder="Enter a subject"
        />
      </div>

      <div>
        <AppTextarea
          field-id="sms-body"
          v-model="form.message_body"
          label="Message body"
          hint="Use clear, concise instructions. A message cannot exceed 480 characters."
          required
          rows="3"
          maxlength="480"
          placeholder="Enter clear, concise emergency instructions for residents..."
        />
        <p class="-mt-3 text-right text-sm tabular-nums text-ink-muted" aria-live="polite">{{ form.message_body.length }} / 480 characters</p>
      </div>

      <div>
        <AppSelect
          field-id="sms-recipients"
          v-model="form.recipient_type"
          label="Target recipients"
          required
        >
          <option value="All">All households in Barangay</option>
          <option value="High Priority">High vulnerability households only</option>
          <option value="Medium">Moderate vulnerability households</option>
          <option value="Low">Low vulnerability households</option>
          <option value="Custom">Choose specific households</option>
        </AppSelect>
      </div>

      <div v-if="form.recipient_type === 'Custom'">
        <label for="sms-household-filter" class="block text-xs font-bold uppercase tracking-wider text-ink-secondary mb-1">
          Households ({{ form.household_ids.length }} selected)
        </label>
        <input
          id="sms-household-filter"
          v-model="householdFilter"
          type="search"
          placeholder="Filter by household #, head of family, or purok..."
          class="mb-2 w-full rounded-xl border border-line bg-sunken/60 px-3.5 py-2 text-xs font-medium text-ink placeholder:text-ink-faint focus:border-navy focus:bg-surface focus:outline-none focus:ring-2 focus:ring-navy-soft"
        />
        <select
          v-model="form.household_ids"
          multiple
          class="h-40 w-full rounded-xl border border-line-strong px-3 py-2 text-xs focus:border-navy focus:outline-none"
        >
          <option v-for="household in filteredHouseholds" :key="household.household_id" :value="household.household_id">
            {{ household.household_number }} — {{ household.head_of_family }} ({{ household.purok }})
          </option>
        </select>
        <p class="mt-1 text-[11px] text-ink-muted">
          Households without a contact number cannot receive the text and are not counted.
        </p>
      </div>

      <AppAlert v-if="formError" tone="danger">{{ formError }}</AppAlert>

      <div class="flex justify-end gap-2.5 pt-2">
        <AppButton type="button" variant="secondary" size="sm" @click="showForm = false">
          Cancel
        </AppButton>
        <AppButton type="submit" :loading="isSending" :disabled="isSending" size="sm">
          {{ isSending ? 'Sending…' : 'Send Broadcast Now' }}
        </AppButton>
      </div>
    </AppCard>

    <!-- Action Feedback Toast -->
    <AppAlert v-if="actionMessage" :tone="actionSuccess ? 'ok' : 'danger'" role="status">{{ actionMessage }}</AppAlert>

    <!-- Loading State -->
    <div v-if="isLoading" class="space-y-4" role="status" aria-label="Loading broadcasts">
      <AppSkeleton v-for="index in 3" :key="index" height="9rem" />
    </div>

    <!-- Empty State -->
    <AppEmptyState v-else-if="notifications.length === 0" title="No broadcasts recorded" description="Sent SMS broadcasts will be listed here with their delivery logs." />

    <!-- Broadcasts Feed -->
    <div v-else class="space-y-4">
      <AppCard
        as="article"
        v-for="n in notifications"
        :key="n.sms_id"
        class="overflow-hidden p-5 sm:p-6"
      >
        <!-- Header & Status Pill -->
        <div class="flex items-start justify-between gap-3 flex-wrap">
          <div class="min-w-0">
            <h2 class="break-words text-base font-bold text-ink">{{ n.subject }}</h2>
            <p class="mt-0.5 text-xs text-ink-faint font-medium">
              Target: <span class="text-ink-secondary font-semibold">{{ n.recipient_type }}</span>
              · {{ n.sent_at ? 'Sent' : 'Created' }} {{ formatDate(n.sent_at || n.created_at) }}
              <template v-if="n.sent_by"> by <span class="text-ink-secondary font-semibold">{{ n.sent_by }}</span></template>
            </p>
          </div>
          <AppBadge :tone="statusTone(n.status)">
            {{ n.status }}
          </AppBadge>
        </div>

        <!-- Message Preview -->
        <p class="mt-3 whitespace-pre-line rounded-xl border border-line bg-sunken/70 p-3.5 font-mono text-sm leading-relaxed text-ink-secondary">
          {{ n.message_body }}
        </p>

        <!-- Sent Counts Summary & Recovery Actions -->
        <div class="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-medium tabular-nums text-ink-muted">
            <span class="text-ok font-bold">{{ n.sent_count }} delivered</span>
            <span>·</span>
            <span class="text-danger font-bold">{{ n.failed_count }} failed</span>
            <span>·</span>
            <span>{{ n.total_recipients }} total recipients</span>
          </div>
          <div v-if="canSendSms" class="flex flex-wrap items-center gap-2">
            <AppButton
              v-if="n.status === 'Pending' || n.status === 'Partially Sent'"
              type="button"
              size="sm"
              variant="secondary"
              :loading="busySmsAction[n.sms_id] === 'reconcile'"
              :disabled="!!busySmsAction[n.sms_id]"
              @click="handleReconcile(n)"
            >
              Refresh Status
            </AppButton>
            <AppButton
              v-if="n.failed_count > 0"
              type="button"
              size="sm"
              variant="secondary"
              :loading="busySmsAction[n.sms_id] === 'retry'"
              :disabled="!!busySmsAction[n.sms_id]"
              @click="handleRetry(n)"
            >
              Retry Failed
            </AppButton>
          </div>
        </div>

        <!-- Delivery Log Drawer/Accordion (logs load on demand from the detail endpoint) -->
        <div v-if="n.total_recipients > 0" class="mt-4 border-t border-line pt-3">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 text-xs font-bold text-navy hover:text-navy transition-colors"
            @click="toggleLogs(n.sms_id)"
          >
            <span>{{ expandedLogs[n.sms_id] ? 'Hide' : 'View' }} delivery audit log ({{ n.logs?.length ?? n.total_recipients }} records)</span>
            <svg class="h-3.5 w-3.5 transition-transform" :class="{ 'rotate-180': expandedLogs[n.sms_id] }" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
            </svg>
          </button>

          <div v-if="expandedLogs[n.sms_id]" class="sa-table-scroll mt-3 overflow-x-auto rounded-xl border border-line">
            <p v-if="!n.logs" class="px-3 py-3 text-xs text-ink-muted">Loading delivery log…</p>
            <table v-else class="w-full min-w-[32rem] text-left text-xs md:min-w-0">
              <thead class="border-b border-line bg-sunken text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                <tr>
                  <th class="py-2 px-3">Contact Number</th>
                  <th class="py-2 px-3">Status</th>
                  <th class="py-2 px-3">Gateway Feedback</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-line">
                <tr v-for="log in n.logs" :key="log.log_id" class="hover:bg-sunken">
                  <td class="py-2 px-3 font-mono font-medium text-ink-secondary tabular-nums">{{ log.contact_number }}</td>
                  <td class="py-2 px-3">
                    <AppBadge :tone="statusTone(log.delivery_status)">
                      {{ log.delivery_status }}
                    </AppBadge>
                  </td>
                  <td class="py-2 px-3 text-ink-muted font-mono text-[11px]">{{ log.gateway_response || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </AppCard>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as announcementsApi from '@/services/announcementsApi'
import * as householdsApi from '@/services/householdsApi'
import { listResults } from '@/services/api'
import { getPermissions } from '@/services/permissions'
import { confirmAction } from '@/services/confirm'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppTextarea from '@/components/ui/AppTextarea.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'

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
const busySmsAction = reactive({})

const permissions = computed(() => getPermissions(authStore.user))
const canSendSms = computed(() => permissions.value.canSendSms)

const subjectOptions = [
  'Emergency Alert',
  'Evacuation Order',
  'Flood Warning',
  'Severe Weather Warning',
  'Public Safety Advisory',
]
const selectedSubject = ref('')
const form = reactive({ subject: '', message_body: '', recipient_type: 'All', household_ids: [] })
const pendingIdempotencyKey = ref('')

function resetIdempotencyKey() {
  pendingIdempotencyKey.value = (typeof crypto !== 'undefined' && crypto.randomUUID)
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

watch(
  () => [form.subject, form.message_body, form.recipient_type, form.household_ids],
  () => {
    if (showForm.value) resetIdempotencyKey()
  },
  { deep: true },
)

const filteredHouseholds = computed(() => {
  const term = householdFilter.value.trim().toLowerCase()
  if (!term) return households.value
  return households.value.filter((household) => [household.household_number, household.head_of_family, household.purok]
    .some((value) => String(value || '').toLowerCase().includes(term)))
})

function statusTone(status) {
  if (status === 'Sent' || status === 'Delivered') return 'ok'
  if (status === 'Partially Sent') return 'ochre'
  if (status === 'Failed') return 'danger'
  if (status === 'Simulated') return 'info'
  return 'neutral'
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
  if (showForm.value && !pendingIdempotencyKey.value) {
    resetIdempotencyKey()
  }
}

async function handleRetry(notification) {
  const confirmed = await confirmAction({
    title: 'Retry failed recipients?',
    message: 'Only failed recipients under the retry attempt limit will be resent.',
    confirmLabel: 'Retry failed',
  })
  if (!confirmed) return
  busySmsAction[notification.sms_id] = 'retry'
  actionMessage.value = ''
  try {
    const { data } = await announcementsApi.retrySmsNotification(notification.sms_id)
    const idx = notifications.value.findIndex((item) => item.sms_id === notification.sms_id)
    if (idx !== -1) notifications.value[idx] = data
    actionSuccess.value = true
    actionMessage.value = data.status === 'Pending' && !data.sent_count
      ? 'Failed recipients have been re-queued for background delivery.'
      : `Retry complete — ${data.sent_count} delivered, ${data.failed_count} failed.`
  } catch (error) {
    const data = error.response?.data
    actionSuccess.value = false
    actionMessage.value = data
      ? Object.values(data).flat().join(' ')
      : 'Could not retry failed recipients right now.'
  } finally {
    delete busySmsAction[notification.sms_id]
  }
}

async function handleReconcile(notification) {
  busySmsAction[notification.sms_id] = 'reconcile'
  actionMessage.value = ''
  try {
    const { data } = await announcementsApi.reconcileSmsNotification(notification.sms_id)
    const idx = notifications.value.findIndex((item) => item.sms_id === notification.sms_id)
    if (idx !== -1) notifications.value[idx] = data
    actionSuccess.value = true
    actionMessage.value = `Status refreshed — ${data.sent_count} delivered, ${data.failed_count} failed.`
  } catch (error) {
    const data = error.response?.data
    actionSuccess.value = false
    actionMessage.value = data
      ? Object.values(data).flat().join(' ')
      : 'Could not refresh delivery statuses right now.'
  } finally {
    delete busySmsAction[notification.sms_id]
  }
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
  if (!permissions.value.canViewSms) {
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
      idempotency_key: pendingIdempotencyKey.value || undefined,
    }
    if (form.recipient_type === 'Custom') payload.household_ids = form.household_ids

    const { data } = await announcementsApi.sendSmsNotification(payload)
    Object.assign(form, { subject: '', message_body: '', recipient_type: 'All', household_ids: [] })
    selectedSubject.value = ''
    householdFilter.value = ''
    pendingIdempotencyKey.value = ''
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
