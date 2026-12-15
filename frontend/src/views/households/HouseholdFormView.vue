<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader
      :title="isEditMode ? 'Edit household' : 'Register a household'"
      :description="isEditMode
        ? 'Update the household head and purok assignment.'
        : 'Add the head of family and every household member below. The household number is assigned by the system.'"
      :breadcrumb="[
        { label: 'SAFE-ALERT', to: { name: 'dashboard' } },
        { label: 'Household records', to: '/households' },
        { label: isEditMode ? 'Edit household' : 'New household' },
      ]"
    />

    <form class="space-y-6" @submit.prevent="handleSubmit">
      <!-- Household details -->
      <section class="rounded-lg border border-line bg-surface p-5 sm:p-6">
        <h2 class="text-lg font-semibold tracking-tight text-ink">Household details</h2>
        <div class="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label class="form-label" for="household-number">Household number</label>
            <input
              id="household-number"
              :value="displayedNumber"
              readonly
              class="form-input is-readonly"
            />
            <p class="mt-1.5 text-sm text-ink-muted">Assigned by the system — numbers are unique and cannot be typed.</p>
          </div>

          <div>
            <label class="form-label" for="purok">Purok</label>
            <select id="purok" v-model="purokChoice" required class="form-input">
              <option disabled value="">Select a purok</option>
              <option v-for="purok in purokOptions" :key="purok" :value="purok">{{ purok }}</option>
              <option :value="NEW_PUROK">＋ Add a new purok…</option>
            </select>
            <div v-if="purokChoice === NEW_PUROK" class="mt-2">
              <label class="form-label" for="new-purok">New purok</label>
              <input
                id="new-purok"
                v-model="newPurok"
                required
                placeholder="e.g. Purok 12"
                class="form-input"
              />
              <p class="mt-1.5 text-sm text-ink-muted">It becomes available in the dropdown for the next household.</p>
            </div>
          </div>

          <div>
            <span id="total-members-label" class="form-label">Total members</span>
            <div
              id="total-members"
              class="form-input is-readonly flex cursor-default select-none items-center pointer-events-none"
              role="status"
              aria-labelledby="total-members-label"
            >
              {{ displayedTotalMembers }}
            </div>
            <p class="mt-1.5 text-sm text-ink-muted">Counted automatically from the family members below.</p>
          </div>

          <div class="sm:col-span-2">
            <label class="form-label" for="head-of-family">Head of family</label>
            <select
              v-if="!isEditMode"
              id="head-of-family"
              v-model="headMemberKey"
              required
              class="form-input"
            >
              <option value="" disabled>Select the head of family</option>
              <option v-for="member in namedMembers" :key="member.key" :value="member.key">
                {{ member.full_name }}{{ member.relationship ? ` · ${member.relationship}` : '' }}
              </option>
            </select>
            <select v-else id="head-of-family" v-model="form.head_of_family" required class="form-input">
              <option value="" disabled>Select the head of family</option>
              <option v-for="name in editHeadOptions" :key="name" :value="name">{{ name }}</option>
            </select>
            <p v-if="!isEditMode && !namedMembers.length" class="mt-1.5 text-sm text-ink-muted">
              Add a family member with a name below, then choose the head of family here.
            </p>
            <p v-else-if="isEditMode" class="mt-1.5 text-sm text-ink-muted">
              Choosing a different member makes them the household head: the “Head of Family” relationship and the
              household contact number follow them.
            </p>
          </div>
        </div>

        <p v-if="isEditMode" class="mt-4 rounded-md border border-line bg-sunken p-3.5 text-sm leading-relaxed text-ink-secondary">
          Contact number, email and the rest of the family are edited from the household page — the head of
          the family's number is used as the household's contact.
        </p>
      </section>

      <!-- Family members -->
      <section v-if="!isEditMode" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">Family members</h2>
            <p class="mt-1 text-sm text-ink-muted">
              The head of family is chosen above; these are the rest of the household. Health flags are assessed by
              the Barangay Healthworker.
            </p>
          </div>
          <AppButton variant="secondary" size="sm" @click="addMember">
            + Add family member
          </AppButton>
        </div>

        <div class="mt-5 space-y-5">
          <article
            v-for="(member, index) in members"
            :key="member.key"
            class="rounded-md border border-line bg-sunken p-5"
          >
            <div class="mb-4 flex items-center justify-between gap-3">
              <h3 class="text-sm font-semibold text-ink">
                {{ isHeadMember(member) ? 'Head of family' : `Family member ${index + 1}` }}
              </h3>
              <button
                v-if="index > 0"
                type="button"
                class="min-h-10 rounded-md px-2 text-sm font-semibold text-danger transition-colors hover:bg-danger-soft"
                @click="removeMember(index)"
              >
                Remove
              </button>
            </div>

            <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div class="lg:col-span-2">
                <label class="form-label">Full name</label>
                <input v-model="member.full_name" required class="form-input" />
              </div>

              <div v-if="isHeadMember(member)">
                <label class="form-label">Email <span class="text-red-600">*</span></label>
                <input v-model="member.email" type="email" required class="form-input" />
                <p class="mt-1.5 text-sm text-ink-muted">Required for the head of family.</p>
              </div>
              <div v-else>
                <label class="form-label">Email <span class="font-normal text-slate-400">(optional)</span></label>
                <input v-model="member.email" type="email" class="form-input" />
              </div>

              <div>
                <label class="form-label">
                  Contact number
                  <span v-if="!isHeadMember(member)" class="font-normal text-slate-400">(optional)</span>
                </label>
                <input
                  v-model="member.contact_number"
                  type="tel"
                  inputmode="numeric"
                  :placeholder="isHeadMember(member) ? '0917…' : ''"
                  class="form-input"
                />
                <p v-if="isHeadMember(member)" class="mt-1.5 text-sm text-ink-muted">
                  The head's number is used as the household's SMS contact.
                </p>
              </div>

              <div v-if="isHeadMember(member)">
                <label class="form-label">Relationship</label>
                <p class="rounded-md border border-line bg-surface px-3.5 py-3 text-base text-ink-secondary">
                  Head of family
                </p>
              </div>
              <div v-else>
                <label class="form-label">Relationship</label>
                <RelationshipSelect v-model="member.relationship" required />
              </div>

              <div>
                <label class="form-label">Birthday</label>
                <input v-model="member.birth_date" type="date" required class="form-input" @change="member.age = calculateAge(member.birth_date)" />
              </div>

              <div>
                <label class="form-label">Age</label>
                <input :value="member.age ?? ''" type="number" readonly class="form-input bg-slate-50 text-slate-500" />
              </div>

              <div>
                <label class="form-label">Sex</label>
                <select v-model="member.sex" required class="form-input">
                  <option disabled value="">Select sex</option>
                  <option>Male</option>
                  <option>Female</option>
                </select>
              </div>

              <div class="sm:col-span-2 lg:col-span-3">
                <label class="form-label">Occupation <span class="font-normal text-slate-400">(optional)</span></label>
                <input v-model="member.occupation" class="form-input" />
              </div>
            </div>

            <!-- Flags: read-only. They are the Barangay Healthworker's assessment. -->
            <div class="mt-4 rounded-md border border-line bg-surface p-3.5">
              <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Flags</p>
              <div class="mt-2 flex flex-wrap items-center gap-2">
                <span
                  v-for="flag in derivedFlags(member)"
                  :key="flag.label"
                  class="inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-semibold"
                  :class="flag.active ? 'border-ok-line bg-ok-soft text-ok' : 'border-line bg-sunken text-ink-faint'"
                >
                  {{ flag.active ? '✓' : '—' }} {{ flag.label }}
                </span>
              </div>
              <p class="mt-2 text-sm leading-relaxed text-ink-muted">
                Senior citizen and child follow from the birthday. PWD, pregnant and other flags are
                assessed by the Barangay Healthworker — the Secretary cannot edit them.
              </p>
            </div>
          </article>
        </div>
      </section>

      <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

      <div class="flex flex-wrap gap-3">
        <AppButton type="submit" :disabled="isSaving" :loading="isSaving">
          {{ isSaving ? 'Saving…' : isEditMode ? 'Save changes' : 'Create household' }}
        </AppButton>
        <AppButton variant="secondary" to="/households">
          Cancel
        </AppButton>
      </div>
    </form>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as householdsApi from '@/services/householdsApi'
import { confirmAction } from '@/services/confirm'
import { calculateAge } from '@/services/age'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import RelationshipSelect from '@/components/households/RelationshipSelect.vue'
import { isHeadRelationship } from '@/services/relationships'

const NEW_PUROK = '__new__'

const route = useRoute()
const router = useRouter()
const isEditMode = computed(() => !!route.params.id)
const isSaving = ref(false)
const errorMessage = ref('')

const puroks = ref([])
const purokChoice = ref('')
const newPurok = ref('')
const nextNumber = ref('')

function newMember(relationship = '') {
  return {
    key: crypto.randomUUID(),
    full_name: '',
    email: '',
    contact_number: '',
    birth_date: '',
    age: null,
    sex: '',
    relationship,
    occupation: '',
  }
}

const members = ref([newMember('Head of Family')])
// The head of family is chosen from the household's own members, never typed.
const headMemberKey = ref(members.value[0].key)
const editMembers = ref([])
const form = reactive({
  household_number: '',
  head_of_family: '',
  purok: '',
  total_members: 1,
})

const namedMembers = computed(() => members.value.filter((member) => (member.full_name || '').trim()))
const headMember = computed(() => members.value.find((member) => member.key === headMemberKey.value) || null)

function isHeadMember(member) {
  return member.key === headMemberKey.value
}

// Keep the head selection pointing at a member that actually has a name.
watch(
  namedMembers,
  (named) => {
    if (!named.length) return
    if (!named.some((member) => member.key === headMemberKey.value)) {
      headMemberKey.value = named[0].key
    }
  },
  { immediate: true },
)

// A member who stops being the head cannot keep the head label; the officer
// re-enters their relationship with the dropdown.
watch(headMemberKey, (nextKey, previousKey) => {
  const previous = members.value.find((member) => member.key === previousKey)
  if (previous && isHeadRelationship(previous.relationship)) previous.relationship = ''
})

// Edit mode: the head can be switched among the members already on record.
const editHeadOptions = computed(() => {
  const names = editMembers.value.map((member) => member.full_name).filter(Boolean)
  const current = (form.head_of_family || '').trim()
  if (current && !names.some((name) => name.toLowerCase() === current.toLowerCase())) {
    names.unshift(current)
  }
  return names
})

// Create mode shows the real next number (from the API); edit mode shows the
// number this household already has.
const displayedNumber = computed(() => (isEditMode.value ? form.household_number : nextNumber.value || 'Generating…'))

// Total members is never typed: it is the number of named member entries in
// create mode, and the stored count (kept in sync by the server) in edit mode.
// The blank starter row is not a resident yet, so it must not count as one.
const displayedTotalMembers = computed(() => (isEditMode.value ? form.total_members : namedMembers.value.length))

// The current value is always offered, even if it is not in the list yet.
const purokOptions = computed(() => {
  const options = [...puroks.value]
  const current = (form.purok || '').trim()
  if (current && !options.includes(current)) options.push(current)
  return options
})

// Senior citizen and child are visible from the birthday; the rest wait for the
// Barangay Healthworker's assessment.
// An unknown birthday means an unknown age — never 0, or an emptied field would
// wrongly light up the "Child" (or "Senior citizen") flag.
function memberAge(member) {
  const calculated = calculateAge(member.birth_date)
  if (calculated !== null) return calculated
  if (member.age === null || member.age === undefined || member.age === '') return null
  const typed = Number(member.age)
  return Number.isFinite(typed) ? typed : null
}

function derivedFlags(member) {
  const age = memberAge(member)
  return [
    { label: 'Senior citizen', active: age !== null && age >= 60 },
    { label: 'PWD', active: false },
    { label: 'Pregnant', active: false },
    { label: 'Child', active: age !== null && age < 18 },
  ]
}

function addMember() {
  members.value.push(newMember())
}

function removeMember(index) {
  const [removed] = members.value.splice(index, 1)
  if (removed && removed.key === headMemberKey.value) {
    headMemberKey.value = members.value[0]?.key || ''
  }
}

onMounted(async () => {
  const purokResponse = await householdsApi.listPuroks()
  puroks.value = purokResponse.data

  if (isEditMode.value) {
    const response = await householdsApi.getHousehold(route.params.id)
    Object.assign(form, response.data)
    purokChoice.value = response.data.purok || ''
    editMembers.value = (response.data.members || []).filter((member) => !member.is_archived)
    const currentHead = (response.data.head_of_family || '').trim().toLowerCase()
    const headOnRecord = editMembers.value.find(
      (member) => (member.full_name || '').trim().toLowerCase() === currentHead,
    ) || editMembers.value.find((member) => isHeadRelationship(member.relationship))
    form.head_of_family = headOnRecord?.full_name || response.data.head_of_family || ''
    return
  }
  if (puroks.value.length === 1) purokChoice.value = puroks.value[0]
  try {
    const numberResponse = await householdsApi.nextHouseholdNumber()
    nextNumber.value = numberResponse.data.household_number
  } catch {
    nextNumber.value = ''
  }
})

async function handleSubmit() {
  const purok = purokChoice.value === NEW_PUROK ? newPurok.value.trim() : purokChoice.value
  if (!purok) {
    errorMessage.value = 'Choose a purok, or add a new one.'
    return
  }

  const confirmed = await confirmAction({
    title: isEditMode.value ? 'Save household changes?' : 'Create this household?',
    message: isEditMode.value
      ? 'The household record will be updated with these changes.'
      : 'This household and its listed members will be added to the barangay records.',
    confirmLabel: isEditMode.value ? 'Save changes' : 'Create household',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSaving.value = true
  errorMessage.value = ''
  try {
    if (isEditMode.value) {
      await householdsApi.updateHousehold(route.params.id, {
        head_of_family: form.head_of_family,
        purok,
      })
      router.push({ name: 'household-detail', params: { id: route.params.id } })
      return
    }

    // The head is the member chosen in the dropdown; it is submitted first so
    // the server keeps its "members[0] is the head" contract, and its
    // relationship is always "Head of Family".
    const head = headMember.value
    if (!head || !(head.full_name || '').trim()) {
      isSaving.value = false
      errorMessage.value = 'Choose the head of family from the household members.'
      return
    }
    const orderedMembers = [head, ...members.value.filter((member) => member.key !== head.key)]

    const payload = {
      purok,
      head_of_family: head.full_name.trim(),
      members: orderedMembers.map(({ key, ...member }) => ({
        ...member,
        full_name: (member.full_name || '').trim(),
        email: (member.email || '').trim() || null,
        contact_number: (member.contact_number || '').trim() || null,
        relationship: member.key === head.key ? 'Head of Family' : member.relationship,
      })),
    }
    const response = await householdsApi.createHousehold(payload)
    router.push({ name: 'household-detail', params: { id: response.data.household_id } })
  } catch (error) {
    const data = error.response?.data
    errorMessage.value = data
      ? Object.entries(data)
          .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
          .join(' | ')
      : 'Failed to save household. Please try again.'
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.form-label {
  @apply mb-1.5 block text-sm font-semibold text-ink-secondary;
}
.form-input {
  @apply h-12 w-full rounded-md border border-line-strong bg-surface px-3.5 text-base text-ink transition-colors placeholder:text-ink-faint focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)];
}
.form-input.is-readonly {
  @apply bg-sunken text-ink-secondary;
}
</style>
