<template>
  <div class="space-y-6 pb-6">
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <nav class="flex items-center gap-2 text-xs font-semibold text-slate-500 mb-2" aria-label="Breadcrumb">
          <router-link :to="{ name: 'dashboard' }" class="transition-colors hover:text-blue-600">SAFE-ALERT</router-link>
          <span class="text-slate-300" aria-hidden="true">/</span>
          <span class="text-slate-800">Accounts</span>
        </nav>
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Barangay Accounts</h1>
        <p class="mt-1 text-xs sm:text-sm font-medium text-slate-500">Authorized system personnel and resident accounts registered under {{ barangayName }}.</p>
      </div>
      <div class="flex w-full flex-wrap gap-3 sm:w-auto lg:flex-nowrap">
        <label class="relative block min-w-0 flex-1 sm:w-72">
          <span class="sr-only">Search accounts</span>
          <input v-model="search" type="search" placeholder="Search name, username, or purok..." class="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-700 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100" />
        </label>
        <label class="block min-w-36 sm:w-40">
          <span class="sr-only">Filter accounts by purok</span>
          <select v-model="purokFilter" class="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-medium text-slate-700 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100">
            <option value="">All puroks</option>
            <option v-for="purok in availablePuroks" :key="purok" :value="purok">{{ purok }}</option>
          </select>
        </label>
        <button type="button" class="rounded-xl border border-blue-200 bg-white px-4 py-2.5 text-sm font-semibold text-blue-700 transition-colors hover:bg-blue-50" @click="toggleResidentForm">
          {{ showResidentCreateForm ? 'Close resident form' : 'Add resident account' }}
        </button>
        <button type="button" class="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700" @click="showCreateForm = !showCreateForm">
          {{ showCreateForm ? 'Close form' : 'Add account' }}
        </button>
      </div>
    </div>

    <form v-if="showCreateForm" class="mb-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm" @submit.prevent="handleCreateAccount">
      <div class="mb-5 flex items-start justify-between gap-4">
        <div>
          <h2 class="text-lg font-bold text-slate-800">Add barangay account</h2>
          <p class="mt-1 text-sm text-slate-500">The account will automatically be assigned to {{ barangayName }}.</p>
        </div>
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1 block text-sm font-medium text-slate-700">Username <span class="font-normal text-slate-400">(suggested, editable)</span></label>
          <input v-model.trim="newAccount.username" autocomplete="off" placeholder="e.g. rdelacruz" class="form-input" @input="usernameManuallyEdited = true" />
          <p class="mt-1 text-xs text-slate-500">Suggested from the name. Leave it blank to let the system generate one.</p>
        </div>
        <div>
          <label class="mb-1 block text-sm font-medium text-slate-700">First name</label>
          <input v-model.trim="newAccount.first_name" class="form-input" />
        </div>
        <div>
          <label class="mb-1 block text-sm font-medium text-slate-700">Last name</label>
          <input v-model.trim="newAccount.last_name" class="form-input" />
        </div>
        <div>
          <label class="mb-1 block text-sm font-medium text-slate-700">Email <span class="font-normal text-slate-400">(required)</span></label>
          <input v-model.trim="newAccount.email" type="email" required class="form-input" />
        </div>
        <div>
          <label class="mb-1 block text-sm font-medium text-slate-700">Contact number <span class="text-red-600">*</span></label>
          <input
            v-model.trim="newAccount.contact_number"
            type="tel"
            inputmode="tel"
            required
            placeholder="e.g. 09171234567"
            class="form-input"
            @input="newAccount.contact_number = sanitizeContactNumber(newAccount.contact_number)"
          />
          <p class="mt-1 text-xs text-slate-500">Required — digits only (spaces, +, - and parentheses are allowed). Evacuation centers use this number when this account is the center's contact person.</p>
        </div>
        <div>
          <label class="mb-1 block text-sm font-medium text-slate-700">Role</label>
          <select v-model="newAccount.role" required class="form-input">
            <option v-for="role in staffRoles" :key="role" :value="role">{{ role }}</option>
          </select>
        </div>
        <div>
          <label for="staff-purok" class="mb-1 block text-sm font-medium text-slate-700">Assigned purok <span class="text-red-600">*</span></label>
          <select id="staff-purok" v-model="purokChoice" required class="form-input">
            <option disabled value="">Select a purok</option>
            <option v-for="purok in purokOptions" :key="purok" :value="purok">{{ purok }}</option>
            <option :value="NEW_PUROK">＋ Add a new purok…</option>
          </select>
          <div v-if="purokChoice === NEW_PUROK" class="mt-2">
            <label for="staff-new-purok" class="sr-only">New purok</label>
            <input id="staff-new-purok" v-model="newPurok" required placeholder="e.g. Purok 12" class="form-input" />
            <p class="mt-1 text-xs text-slate-500">It becomes available for households and other accounts.</p>
          </div>
        </div>
        <p class="sm:col-span-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
          New accounts are active when created. You can set an account to inactive later from the list below.
        </p>
        <fieldset class="sm:col-span-2">
          <legend class="mb-2 text-sm font-medium text-slate-700">Deliver generated credentials</legend>
          <div class="grid gap-3 sm:grid-cols-2">
            <label class="credential-option" :class="newAccount.credential_delivery === 'email' ? 'credential-option-selected' : ''">
              <input v-model="newAccount.credential_delivery" type="radio" value="email" class="mt-0.5" />
              <span><strong>Email credentials</strong><small>Send the username and generated password to the account email.</small></span>
            </label>
            <label class="credential-option" :class="newAccount.credential_delivery === 'screen' ? 'credential-option-selected' : ''">
              <input v-model="newAccount.credential_delivery" type="radio" value="screen" class="mt-0.5" />
              <span><strong>Show once on screen</strong><small>Display the generated password once after account creation.</small></span>
            </label>
          </div>
        </fieldset>
      </div>
      <p v-if="createError" class="mt-4 text-sm text-red-600">{{ createError }}</p>
      <div class="mt-5 flex gap-3">
        <button type="submit" :disabled="isCreating" class="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300">
          {{ isCreating ? 'Creating...' : 'Create account' }}
        </button>
        <button type="button" class="rounded-lg bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200" @click="showCreateForm = false">Cancel</button>
      </div>
    </form>

    <form v-if="showResidentCreateForm" class="mb-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm" @submit.prevent="handleCreateResidentAccount">
      <div class="mb-5">
        <h2 class="text-lg font-bold text-slate-800">Create resident account</h2>
        <p class="mt-1 text-sm text-slate-500">Link the account to a household in {{ barangayName }}.</p>
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="sm:col-span-2">
          <label for="resident-household" class="mb-1 block text-sm font-medium text-slate-700">Household</label>
          <input
            v-model="residentSearch"
            type="search"
            placeholder="Search household #, head of family, or purok..."
            class="mb-2 form-input"
          />
          <select id="resident-household" v-model="newResident.household_id" required class="form-input">
            <option value="" disabled>Select a household</option>
            <option v-for="household in filteredResidentCandidates" :key="household.household_id" :value="household.household_id">
              {{ household.household_number }} — {{ household.head_of_family }} ({{ household.purok }})
            </option>
          </select>
          <p v-if="isLoadingCandidates" class="mt-1 text-xs text-slate-500">Loading households…</p>
          <p v-else-if="residentCandidates.length === 0" class="mt-1 text-xs text-slate-500">
            Every household already has a resident account. Register a new household first.
          </p>
          <p v-else-if="selectedHousehold" class="mt-1 text-xs text-slate-500">
            Credentials go to the head of the family's email:
            <span v-if="selectedHousehold.head_email" class="font-medium text-slate-700">{{ selectedHousehold.head_email }}</span>
            <span v-else class="font-medium text-amber-700">
              none recorded on this household — add it on the household page first.
            </span>
          </p>
        </div>
        <div>
          <span class="mb-1 block text-sm font-medium text-slate-700">Username</span>
          <p class="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-sm text-slate-700">
            {{ residentUsername || 'Select a household' }}
          </p>
          <p class="mt-1 text-xs text-slate-500">Generated from the household number — no typing, no collisions, and easy to look up later.</p>
        </div>
        <div>
          <label for="resident-first-name" class="mb-1 block text-sm font-medium text-slate-700">First name <span class="font-normal text-slate-400">(optional)</span></label>
          <input id="resident-first-name" v-model.trim="newResident.first_name" class="form-input" />
        </div>
        <div>
          <label for="resident-last-name" class="mb-1 block text-sm font-medium text-slate-700">Last name <span class="font-normal text-slate-400">(optional)</span></label>
          <input id="resident-last-name" v-model.trim="newResident.last_name" class="form-input" />
        </div>
        <fieldset class="sm:col-span-2">
          <legend class="mb-2 text-sm font-medium text-slate-700">Deliver generated credentials</legend>
          <div class="grid gap-3 sm:grid-cols-2">
            <label class="credential-option" :class="newResident.credential_delivery === 'email' ? 'credential-option-selected' : ''">
              <input v-model="newResident.credential_delivery" type="radio" value="email" class="mt-0.5" />
              <span><strong>Email credentials</strong><small>Send credentials to the resident’s email address.</small></span>
            </label>
            <label class="credential-option" :class="newResident.credential_delivery === 'screen' ? 'credential-option-selected' : ''">
              <input v-model="newResident.credential_delivery" type="radio" value="screen" class="mt-0.5" />
              <span><strong>Show once on screen</strong><small>Display the generated password once after creation.</small></span>
            </label>
          </div>
        </fieldset>
      </div>
      <p v-if="residentCreateError" class="mt-4 text-sm text-red-600" role="alert">{{ residentCreateError }}</p>
      <div class="mt-5 flex gap-3">
        <button type="submit" :disabled="isCreatingResident || residentCandidates.length === 0" class="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300">
          {{ isCreatingResident ? 'Creating...' : 'Create resident account' }}
        </button>
        <button type="button" class="rounded-lg bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200" @click="showResidentCreateForm = false">Cancel</button>
      </div>
    </form>

    <div v-if="isLoading" class="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500 shadow-sm">Loading accounts...</div>
    <div v-else-if="errorMessage" class="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{{ errorMessage }}</div>
    <div v-else class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[700px] text-left text-sm">
          <thead class="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th class="px-5 py-3">Account</th>
              <th class="px-5 py-3">Role</th>
              <th class="px-5 py-3">Assigned purok</th>
              <th class="px-5 py-3">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <template v-for="account in filteredAccounts" :key="account.user_id">
            <tr class="hover:bg-slate-50">
              <td class="px-5 py-4">
                <div class="flex items-center gap-3">
                  <div class="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full bg-blue-100 text-xs font-bold text-blue-700">
                    <img v-if="account.avatar" :src="account.avatar" alt="" class="h-full w-full object-cover" />
                    <span v-else>{{ initials(account) }}</span>
                  </div>
                  <div>
                    <button
                      v-if="account.role === 'Resident' && account.resident_household_id"
                      type="button"
                      class="inline-flex min-h-11 flex-col items-start justify-center rounded-sm text-left font-semibold text-slate-800 hover:text-blue-700 focus-visible:outline-2 focus-visible:outline-blue-700"
                      :aria-expanded="expandedHouseholdUserId === account.user_id"
                      :aria-label="`${expandedHouseholdUserId === account.user_id ? 'Hide' : 'View'} household members for ${account.username}`"
                      @click="toggleHouseholdMembers(account)"
                    >
                      <span>{{ account.first_name || account.last_name ? `${account.first_name} ${account.last_name}`.trim() : account.username }}</span>
                      <span class="mt-0.5 block text-xs font-medium text-blue-700">{{ expandedHouseholdUserId === account.user_id ? 'Hide household members' : 'View household members' }}</span>
                    </button>
                    <p v-else class="font-semibold text-slate-800">{{ account.first_name || account.last_name ? `${account.first_name} ${account.last_name}`.trim() : account.username }}</p>
                    <p class="text-xs text-slate-500">@{{ account.username }}<a v-if="account.email" :href="`mailto:${account.email}`" class="hover:text-blue-700">{{ account.email }}</a></p>
                  </div>
                </div>
              </td>
              <td class="px-5 py-4 text-slate-700">{{ account.role }}</td>
              <td class="px-5 py-4 text-slate-600">{{ account.assigned_purok || '—' }}</td>
              <td class="px-5 py-4">
                <label class="sr-only" :for="`status-${account.user_id}`">Account status for {{ account.username }}</label>
                <select
                  :id="`status-${account.user_id}`"
                  :value="account.status"
                  :disabled="savingStatusId === account.user_id || account.role === 'Barangay Secretary'"
                  :title="account.role === 'Barangay Secretary' ? 'The Barangay Secretary account must stay active' : ''"
                  :class="statusClass(account.status)"
                  class="rounded-full border-0 px-2.5 py-1 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-blue-400 disabled:cursor-wait"
                  @change="handleStatusChange(account, $event)"
                >
                  <option>Active</option>
                  <option>Inactive</option>
                </select>
              </td>
            </tr>
            <tr v-if="expandedHouseholdUserId === account.user_id" class="bg-slate-50/80">
              <td colspan="4" class="px-5 py-4">
                <p v-if="loadingHouseholdUserId === account.user_id" class="text-sm text-slate-600" role="status">Loading household members…</p>
                <div v-else-if="householdMemberErrors[account.user_id]" class="flex flex-wrap items-center gap-3 text-sm text-amber-900" role="status">
                  <span>{{ householdMemberErrors[account.user_id] }}</span>
                  <button type="button" class="min-h-10 rounded-md px-2 font-semibold underline underline-offset-2" @click="loadHouseholdMembers(account)">Try again</button>
                </div>
                <ul v-else-if="householdMembersByUser[account.user_id]?.length" class="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  <li v-for="member in householdMembersByUser[account.user_id]" :key="member.member_id" class="rounded-lg border border-slate-200 bg-white px-3 py-2.5">
                    <span class="block text-sm font-semibold text-slate-800">{{ member.full_name }}</span>
                    <span class="mt-0.5 block text-xs text-slate-600">{{ member.relationship || 'Household member' }}<span v-if="member.age !== null && member.age !== undefined"> · {{ member.age }} years old</span></span>
                  </li>
                </ul>
                <p v-else class="text-sm text-slate-600">No household members are recorded for this account.</p>
              </td>
            </tr>
            </template>
            <tr v-if="filteredAccounts.length === 0">
              <td colspan="4" class="px-5 py-10 text-center text-slate-500">No matching accounts found.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-if="credentialNotice" class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" role="presentation" @click.self="closeCredentialNotice" @keydown.escape="closeCredentialNotice">
      <section class="w-full max-w-md rounded-2xl border border-emerald-200 bg-white p-6 shadow-2xl" role="dialog" aria-modal="true" aria-labelledby="credentials-dialog-title">
        <div class="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 ring-1 ring-emerald-100" aria-hidden="true">✓</div>
        <h2 id="credentials-dialog-title" class="mt-4 text-lg font-bold text-slate-900">Account created</h2>
        <p class="mt-2 text-sm leading-6 text-slate-600">Record these credentials now. For security, this generated password will not be shown again. The user will be asked to choose their own password at first sign-in.</p>
        <dl class="mt-5 overflow-hidden rounded-xl border border-slate-200 text-sm">
          <div class="border-b border-slate-200 bg-slate-50 px-4 py-3"><dt class="text-xs font-semibold uppercase tracking-wide text-slate-500">Username</dt><dd class="mt-1 font-mono font-semibold text-slate-900">{{ credentialNotice.username }}</dd></div>
          <div class="px-4 py-3"><dt class="text-xs font-semibold uppercase tracking-wide text-slate-500">Generated password</dt><dd class="mt-1 break-all font-mono font-semibold text-slate-900">{{ credentialNotice.password }}</dd></div>
        </dl>
        <p v-if="copyMessage" class="mt-3 text-sm font-medium text-emerald-700" role="status">{{ copyMessage }}</p>
        <div class="mt-6 flex flex-wrap justify-end gap-3">
          <button type="button" class="min-h-11 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-300" @click="copyCredentials">Copy credentials</button>
          <button type="button" class="min-h-11 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-300" @click="closeCredentialNotice">I have recorded it</button>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import * as authApi from '@/services/authApi'
import * as householdsApi from '@/services/householdsApi'
import { residentUsernamePreview, suggestStaffUsername } from '@/services/username'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const accounts = ref([])
const search = ref('')
const purokFilter = ref('')
const isLoading = ref(true)
const errorMessage = ref('')
const showCreateForm = ref(false)
const showResidentCreateForm = ref(false)
const isCreating = ref(false)
const createError = ref('')
const isCreatingResident = ref(false)
const residentCreateError = ref('')
const savingStatusId = ref(null)
const expandedHouseholdUserId = ref(null)
const loadingHouseholdUserId = ref(null)
const householdMembersByUser = ref({})
const householdMemberErrors = ref({})
const credentialNotice = ref(null)
const copyMessage = ref('')
const barangayName = computed(() => authStore.user?.barangay_name || 'your barangay')
// One Barangay Secretary exists per barangay (the account manager), so it is
// not offered here — and the API rejects creating a second one.
const staffRoles = ['BDRRMC Chairperson', 'Barangay Kagawad/Tanod', 'Barangay Healthworker']

// A contact number is digits, with the separators people actually type. Anything
// else is dropped as it is typed, so a letter never lands in the field.
function sanitizeContactNumber(value) {
  return (value || '').replace(/[^0-9+\-() ]/g, '')
}
const newAccount = reactive({
  username: '', first_name: '', last_name: '', email: '', contact_number: '', credential_delivery: 'email',
  role: 'Barangay Kagawad/Tanod',
})

// Assigned purok is a required choice for every official account.
const NEW_PUROK = '__new__'
const puroks = ref([])
const purokChoice = ref('')
const newPurok = ref('')
const purokOptions = computed(() => puroks.value)

// Resident account form: only households that still need an account are listed.
const residentCandidates = ref([])
const residentSearch = ref('')
const isLoadingCandidates = ref(false)
const newResident = reactive({ household_id: '', first_name: '', last_name: '', credential_delivery: 'email' })
const filteredResidentCandidates = computed(() => {
  const term = residentSearch.value.trim().toLowerCase()
  if (!term) return residentCandidates.value
  return residentCandidates.value.filter((household) => [household.household_number, household.head_of_family, household.purok]
    .some((value) => String(value || '').toLowerCase().includes(term)))
})
const usernameManuallyEdited = ref(false)
const selectedHousehold = computed(() => residentCandidates.value.find((household) => household.household_id === newResident.household_id) || null)
const residentUsername = computed(() => (
  selectedHousehold.value ? residentUsernamePreview(selectedHousehold.value.household_number) : ''
))
const availablePuroks = computed(() => [...new Set(accounts.value.map((account) => account.assigned_purok).filter(Boolean))]
  .sort((a, b) => a.localeCompare(b, 'en', { numeric: true })))
const filteredAccounts = computed(() => {
  const term = search.value.trim().toLowerCase()
  return accounts.value.filter((account) => {
    const matchesSearch = !term || [account.username, account.first_name, account.last_name, account.email, account.role, account.assigned_purok]
      .some((value) => value?.toLowerCase().includes(term))
    const matchesPurok = !purokFilter.value || account.assigned_purok === purokFilter.value
    return matchesSearch && matchesPurok
  })
})

onMounted(async () => {
  try {
    const [accountsResponse, puroksResponse] = await Promise.all([
      authApi.listBarangayAccounts(),
      householdsApi.listPuroks(),
    ])
    accounts.value = accountsResponse.data
    puroks.value = puroksResponse.data
  } catch {
    errorMessage.value = 'Unable to load barangay accounts.'
  } finally {
    isLoading.value = false
  }
})

async function toggleResidentForm() {
  if (showResidentCreateForm.value) {
    showResidentCreateForm.value = false
    return
  }
  showResidentCreateForm.value = true
  residentCreateError.value = ''
  residentSearch.value = ''
  await loadResidentCandidates()
}

async function loadResidentCandidates() {
  isLoadingCandidates.value = true
  try {
    const response = await householdsApi.listResidentCandidates()
    residentCandidates.value = response.data
  } catch {
    residentCandidates.value = []
    residentCreateError.value = 'Unable to load households. Please try again.'
  } finally {
    isLoadingCandidates.value = false
  }
}

// Keep the staff username in step with the name until the Secretary edits it.
watch(
  () => [newAccount.first_name, newAccount.last_name],
  () => {
    if (!usernameManuallyEdited.value) {
      newAccount.username = suggestStaffUsername(newAccount.first_name, newAccount.last_name)
    }
  },
)

function initials(account) {
  return `${account.first_name?.[0] || ''}${account.last_name?.[0] || ''}`.toUpperCase() || account.username.slice(0, 2).toUpperCase()
}

function statusClass(status) {
  return status === 'Active' ? 'bg-emerald-100 text-emerald-700' : status === 'Archived' ? 'bg-slate-200 text-slate-600' : 'bg-amber-100 text-amber-700'
}

async function handleCreateAccount() {
  const assignedPurok = purokChoice.value === NEW_PUROK ? newPurok.value.trim() : purokChoice.value
  if (!assignedPurok) {
    createError.value = 'Choose the purok this account is assigned to.'
    return
  }
  if (!newAccount.email || !newAccount.email.trim()) {
    createError.value = 'Email is required when creating an account.'
    return
  }
  if (!newAccount.credential_delivery) {
    createError.value = 'Please select how to deliver credentials (email or screen).'
    return
  }
  isCreating.value = true
  createError.value = ''
  try {
    // Status is not sent: a new account is always active, and can be set to
    // inactive later from the list.
    const response = await authApi.createBarangayAccount({ ...newAccount, assigned_purok: assignedPurok })
    showCredentialNotice(response.data)
    const account = { ...response.data }
    delete account.temporary_password
    accounts.value.push(account)
    if (!puroks.value.includes(assignedPurok)) {
      puroks.value = [...puroks.value, assignedPurok].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }))
    }
    usernameManuallyEdited.value = false
    Object.assign(newAccount, {
      username: '', first_name: '', last_name: '', email: '', contact_number: '', credential_delivery: 'email',
      role: 'Barangay Kagawad/Tanod',
    })
    purokChoice.value = ''
    newPurok.value = ''
    showCreateForm.value = false
  } catch (error) {
    const data = error.response?.data
    createError.value = typeof data === 'object' ? Object.values(data).flat().join(' ') : 'Unable to create the account.'
  } finally {
    isCreating.value = false
  }
}

async function handleCreateResidentAccount() {
  if (!newResident.household_id) {
    residentCreateError.value = 'Choose the household this resident belongs to.'
    return
  }
  if (!newResident.credential_delivery) {
    residentCreateError.value = 'Please select how to deliver credentials (email or screen).'
    return
  }
  isCreatingResident.value = true
  residentCreateError.value = ''
  try {
    // No email is sent: the account uses the head of the family's email, which
    // is also where the credentials go.
    const response = await authApi.createResidentAccount({ ...newResident })
    showCredentialNotice(response.data)
    const account = { ...response.data }
    delete account.temporary_password
    accounts.value.push(account)
    residentCandidates.value = residentCandidates.value.filter(
      (household) => household.household_id !== newResident.household_id,
    )
    Object.assign(newResident, { household_id: '', first_name: '', last_name: '', credential_delivery: 'email' })
    showResidentCreateForm.value = false
  } catch (error) {
    const data = error.response?.data
    residentCreateError.value = data && typeof data === 'object' ? Object.values(data).flat().join(' ') : 'Unable to create the resident account.'
  } finally {
    isCreatingResident.value = false
  }
}

function showCredentialNotice(account) {
  if (!account.temporary_password) return
  credentialNotice.value = { username: account.username, password: account.temporary_password }
  copyMessage.value = ''
}

async function copyCredentials() {
  const credentials = `Username: ${credentialNotice.value.username}\nPassword: ${credentialNotice.value.password}`
  try {
    await navigator.clipboard.writeText(credentials)
    copyMessage.value = 'Credentials copied. Store them securely.'
  } catch {
    copyMessage.value = 'Copy is unavailable. Select and copy the credentials above.'
  }
}

function closeCredentialNotice() {
  credentialNotice.value = null
  copyMessage.value = ''
}

async function toggleHouseholdMembers(account) {
  if (expandedHouseholdUserId.value === account.user_id) {
    expandedHouseholdUserId.value = null
    return
  }
  expandedHouseholdUserId.value = account.user_id
  if (!householdMembersByUser.value[account.user_id]) {
    await loadHouseholdMembers(account)
  }
}

async function loadHouseholdMembers(account) {
  loadingHouseholdUserId.value = account.user_id
  householdMemberErrors.value = { ...householdMemberErrors.value, [account.user_id]: '' }
  try {
    const response = await householdsApi.getHousehold(account.resident_household_id)
    householdMembersByUser.value = {
      ...householdMembersByUser.value,
      [account.user_id]: (response.data.members || []).filter((member) => !member.is_archived),
    }
  } catch {
    householdMemberErrors.value = {
      ...householdMemberErrors.value,
      [account.user_id]: 'Household members could not be loaded.',
    }
  } finally {
    loadingHouseholdUserId.value = null
  }
}

async function handleStatusChange(account, event) {
  const status = event.target.value
  if (status === account.status) return
  savingStatusId.value = account.user_id
  try {
    const response = await authApi.updateBarangayAccount(account.user_id, { status })
    Object.assign(account, response.data)
  } catch (error) {
    event.target.value = account.status
    errorMessage.value = error.response?.data?.status?.[0] || 'Unable to update the account status.'
  } finally {
    savingStatusId.value = null
  }
}
</script>

<style scoped>
.form-input {
  @apply w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100;
}

.credential-option {
  @apply flex min-h-20 cursor-pointer gap-3 rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-700 transition-colors hover:border-blue-300 hover:bg-blue-50/40;
}

.credential-option-selected {
  @apply border-blue-500 bg-blue-50 ring-1 ring-blue-200;
}

.credential-option strong, .credential-option small {
  @apply block;
}

.credential-option small {
  @apply mt-1 leading-5 text-slate-500;
}
</style>
