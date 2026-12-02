<template>
  <div class="mx-auto max-w-5xl p-6">
    <div class="mb-6">
      <p class="text-sm text-slate-500">Household Records / {{ isEditMode ? 'Edit' : 'New Household' }}</p>
      <h1 class="mt-1 text-2xl font-bold text-slate-800">{{ isEditMode ? 'Edit Household' : 'Register a Household' }}</h1>
      <p v-if="!isEditMode" class="mt-1 text-sm text-slate-500">
        Add the head of family and every household member below. The household number is assigned by the system.
      </p>
    </div>

    <form class="space-y-6" @submit.prevent="handleSubmit">
      <!-- Household details -->
      <section class="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 class="text-lg font-bold text-slate-800">Household details</h2>
        <div class="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label class="form-label" for="household-number">Household number</label>
            <input
              id="household-number"
              :value="displayedNumber"
              readonly
              class="form-input bg-slate-50 text-slate-500"
            />
            <p class="mt-1 text-xs text-slate-500">Assigned by the system — numbers are unique and cannot be typed.</p>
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
              <p class="mt-1 text-xs text-slate-500">It becomes available in the dropdown for the next household.</p>
            </div>
          </div>

          <div>
            <label class="form-label" for="total-members">Total members</label>
            <input
              id="total-members"
              :value="displayedTotalMembers"
              readonly
              class="form-input bg-slate-50 text-slate-500"
            />
            <p class="mt-1 text-xs text-slate-500">Counted automatically from the family members below.</p>
          </div>

          <div v-if="isEditMode">
            <label class="form-label" for="head-of-family">Head of family</label>
            <input id="head-of-family" v-model="form.head_of_family" required class="form-input" />
          </div>
        </div>

        <p v-if="isEditMode" class="mt-4 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
          Contact number, email and the rest of the family are edited from the household page — the head of
          the family's number is used as the household's contact.
        </p>
      </section>

      <!-- Family members -->
      <section v-if="!isEditMode" class="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="text-lg font-bold text-slate-800">Family members</h2>
            <p class="mt-1 text-sm text-slate-500">
              The first entry is the head of family. Health flags are assessed by the Barangay Healthworker.
            </p>
          </div>
          <button
            type="button"
            class="rounded-lg bg-blue-50 px-3 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-100"
            @click="addMember"
          >
            + Add family member
          </button>
        </div>

        <div class="mt-5 space-y-5">
          <article
            v-for="(member, index) in members"
            :key="member.key"
            class="rounded-xl border border-slate-200 p-5"
          >
            <div class="mb-4 flex items-center justify-between gap-3">
              <h3 class="font-semibold text-slate-800">
                {{ index === 0 ? 'Head of Family' : `Family Member ${index + 1}` }}
              </h3>
              <button
                v-if="index > 0"
                type="button"
                class="text-sm font-semibold text-red-600 hover:text-red-700"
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

              <div v-if="index === 0">
                <label class="form-label">Email <span class="text-red-600">*</span></label>
                <input v-model="member.email" type="email" required class="form-input" />
                <p class="mt-1 text-xs text-slate-500">Required for the head of family.</p>
              </div>
              <div v-else>
                <label class="form-label">Email <span class="font-normal text-slate-400">(optional)</span></label>
                <input v-model="member.email" type="email" class="form-input" />
              </div>

              <div>
                <label class="form-label">
                  Contact number
                  <span v-if="index !== 0" class="font-normal text-slate-400">(optional)</span>
                </label>
                <input
                  v-model="member.contact_number"
                  type="tel"
                  inputmode="numeric"
                  :placeholder="index === 0 ? '0917…' : ''"
                  class="form-input"
                />
                <p v-if="index === 0" class="mt-1 text-xs text-slate-500">
                  The head's number is used as the household's SMS contact.
                </p>
              </div>

              <div v-if="index === 0">
                <label class="form-label">Relationship</label>
                <p class="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-slate-700">
                  Head of Family
                </p>
              </div>
              <div v-else>
                <label class="form-label">Relationship</label>
                <input v-model="member.relationship" placeholder="e.g. Spouse, Child, Parent" required class="form-input" />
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
            <div class="mt-4 rounded-lg bg-slate-50 p-3">
              <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">Flags</p>
              <div class="mt-2 flex flex-wrap items-center gap-2 text-xs">
                <span
                  v-for="flag in derivedFlags(member)"
                  :key="flag.label"
                  class="inline-flex items-center gap-1 rounded-full px-2.5 py-1 font-semibold"
                  :class="flag.active ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200/70 text-slate-500'"
                >
                  {{ flag.active ? '✓' : '—' }} {{ flag.label }}
                </span>
              </div>
              <p class="mt-2 text-xs text-slate-500">
                Senior citizen and child follow from the birthday. PWD, pregnant and other flags are
                assessed by the Barangay Healthworker — the Secretary cannot edit them.
              </p>
            </div>
          </article>
        </div>
      </section>

      <p v-if="errorMessage" class="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">{{ errorMessage }}</p>

      <div class="flex gap-3">
        <button
          type="submit"
          :disabled="isSaving"
          class="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300"
        >
          {{ isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Create Household' }}
        </button>
        <router-link to="/households" class="rounded-lg bg-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-300">
          Cancel
        </router-link>
      </div>
    </form>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as householdsApi from '@/services/householdsApi'
import { calculateAge } from '@/services/age'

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
const form = reactive({
  household_number: '',
  head_of_family: '',
  purok: '',
  total_members: 1,
})

// Create mode shows the real next number (from the API); edit mode shows the
// number this household already has.
const displayedNumber = computed(() => (isEditMode.value ? form.household_number : nextNumber.value || 'Generating…'))

// Total members is never typed: it is the number of member entries in create
// mode, and the stored count (kept in sync by the server) in edit mode.
const displayedTotalMembers = computed(() => (isEditMode.value ? form.total_members : members.value.length))

// The current value is always offered, even if it is not in the list yet.
const purokOptions = computed(() => {
  const options = [...puroks.value]
  const current = (form.purok || '').trim()
  if (current && !options.includes(current)) options.push(current)
  return options
})

// Senior citizen and child are visible from the birthday; the rest wait for the
// Barangay Healthworker's assessment.
function derivedFlags(member) {
  const age = Number(member.age ?? calculateAge(member.birth_date))
  return [
    { label: 'Senior citizen', active: Number.isFinite(age) && age >= 60 },
    { label: 'PWD', active: false },
    { label: 'Pregnant', active: false },
    { label: 'Child', active: Number.isFinite(age) && age < 18 },
  ]
}

function addMember() {
  members.value.push(newMember())
}

function removeMember(index) {
  members.value.splice(index, 1)
}

onMounted(async () => {
  const purokResponse = await householdsApi.listPuroks()
  puroks.value = purokResponse.data

  if (isEditMode.value) {
    const response = await householdsApi.getHousehold(route.params.id)
    Object.assign(form, response.data)
    purokChoice.value = response.data.purok || ''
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

    // The head's relationship is always "Head of Family" — it is not an input.
    // Contact numbers live on each member now; the household inherits the head's.
    const payload = {
      purok,
      head_of_family: members.value[0].full_name,
      members: members.value.map(({ key, ...member }, index) => ({
        ...member,
        email: (member.email || '').trim() || null,
        contact_number: (member.contact_number || '').trim() || null,
        relationship: index === 0 ? 'Head of Family' : member.relationship,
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
.form-label { @apply mb-1 block text-sm font-medium text-slate-700; }
.form-input { @apply w-full rounded-lg border border-slate-300 px-3 py-2 text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100; }
</style>
