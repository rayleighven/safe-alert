<template>
  <div class="min-h-screen bg-slate-50">
    <AppNavBar />
    <main class="p-6 max-w-2xl mx-auto">
      <h1 class="text-2xl font-bold text-slate-800 mb-6">
        {{ isEditMode ? 'Edit Evacuation Center' : 'New Evacuation Center' }}
      </h1>

      <form @submit.prevent="handleSubmit" class="space-y-4 bg-white rounded-xl shadow-sm p-6">
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Name</label>
          <input
            v-model="form.name"
            type="text"
            required
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Address</label>
          <textarea
            v-model="form.address"
            required
            rows="2"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          ></textarea>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="block text-sm font-medium text-slate-700 mb-1">Capacity</label>
            <input
              v-model.number="form.capacity"
              type="number"
              min="1"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label class="block text-sm font-medium text-slate-700 mb-1">Current Occupancy</label>
            <input
              v-model.number="form.current_occupancy"
              type="number"
              min="0"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Status</label>
          <select
            v-model="form.status"
            required
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="Active">Active</option>
            <option value="Inactive">Inactive</option>
            <option value="Under Maintenance">Under Maintenance</option>
          </select>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label for="center-contact-person" class="block text-sm font-medium text-slate-700 mb-1">Contact Person</label>
            <select
              id="center-contact-person"
              v-model="form.contact_person_account"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">— Select a barangay account —</option>
              <option
                v-if="legacyContactPerson"
                :value="LEGACY_CONTACT_VALUE"
              >
                {{ legacyContactPerson }} (saved name, not linked to an account)
              </option>
              <option v-for="candidate in contactCandidates" :key="candidate.user_id" :value="candidate.user_id">
                {{ candidate.full_name }} — {{ candidate.role }}
              </option>
            </select>
            <p class="mt-1 text-xs text-slate-500">
              Names come from the barangay's accounts. Choose one to use that person's real name and phone number.
            </p>
          </div>
          <div>
            <label for="center-contact-number" class="block text-sm font-medium text-slate-700 mb-1">Contact Number</label>
            <input
              id="center-contact-number"
              :value="contactNumberDisplay"
              type="text"
              readonly
              aria-readonly="true"
              placeholder="Set on the linked account"
              class="w-full cursor-not-allowed rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-slate-600 focus:outline-none"
            />
            <p class="mt-1 text-xs text-slate-500">
              Taken from the selected account and not editable here — update the number on that account instead.
            </p>
          </div>
        </div>

        <div>
          <span class="mb-1 block text-sm font-medium text-slate-700">Evacuation Center Image</span>
          <div class="flex flex-wrap items-center gap-3">
            <label for="center-photo" class="inline-flex max-w-full cursor-pointer items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50">
              <svg class="h-4 w-4 shrink-0 text-slate-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5 8.25 11.25l4.5 4.5M14.25 13.5l2.25-2.25L21 15.75M3 19.5h18M3 4.5h18v15H3z" />
              </svg>
              <span class="truncate">{{ photoFile ? photoFile.name : 'Choose Image' }}</span>
            </label>
            <input id="center-photo" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="handlePhotoChange" />
            <button v-if="photoFile" type="button" @click="handleRemovePhoto" class="text-sm font-medium text-red-600 hover:text-red-700">
              Remove selected file
            </button>
          </div>
          <p class="mt-1 text-xs text-slate-500">PNG, JPG, or WEBP. Maximum 5 MB.</p>
          <p v-if="photoError" class="mt-1 text-xs text-red-600" role="alert">{{ photoError }}</p>
          <p v-else-if="photoFile" class="mt-1 text-xs text-blue-700">A new image is ready — it replaces the current one when you save.</p>
          <p v-else-if="savedPhoto || form.photo_url" class="mt-1 text-xs text-slate-500">This image is already attached. Saving without choosing a new file keeps it.</p>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Image URL</label>
          <input
            v-model="form.photo_url"
            type="url"
            placeholder="https://example.com/evacuation-center.jpg"
            :disabled="!!photoFile"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-slate-100 disabled:text-slate-400"
            @input="handlePhotoUrlInput"
          />
          <p v-if="photoFile" class="mt-1 text-xs text-slate-500">An uploaded image takes priority — remove it above to use a URL instead.</p>
        </div>

        <div v-if="photoPreview" class="rounded-lg border border-slate-200 p-3">
          <p class="mb-2 text-xs font-medium text-slate-500">{{ photoFile ? 'New image preview' : 'Current image' }}</p>
          <ImageWithFallback :src="photoPreview" alt="Evacuation center preview" img-class="h-40 w-full rounded-lg object-cover" fallback-class="h-40 w-full rounded-lg" />
        </div>

        <div>
          <span class="mb-1 block text-sm font-medium text-slate-700">Location on the map</span>
          <p class="mb-2 text-xs text-slate-500">
            Click the map to pin where this evacuation center is, or start from your current location.
          </p>
          <MapLocationPicker v-model:latitude="form.latitude" v-model:longitude="form.longitude" />
        </div>

        <p v-if="errorMessage" class="text-sm text-red-600">{{ errorMessage }}</p>

        <div class="flex gap-3">
          <button
            type="submit"
            :disabled="isSaving"
            class="bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white font-medium rounded-lg px-4 py-2"
          >
            {{ isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Create Center' }}
          </button>
          <router-link
            to="/evacuation-centers"
            class="bg-slate-200 hover:bg-slate-300 text-slate-700 font-medium rounded-lg px-4 py-2"
          >
            Cancel
          </router-link>
        </div>
      </form>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppNavBar from '@/components/AppNavBar.vue'
import ImageWithFallback from '@/components/ImageWithFallback.vue'
import MapLocationPicker from '@/components/MapLocationPicker.vue'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'

const route = useRoute()
const router = useRouter()

const isEditMode = computed(() => !!route.params.id)
const isSaving = ref(false)
const errorMessage = ref('')
const photoFile = ref(null)
const photoPreview = ref('')
const savedPhoto = ref('')
const photoError = ref('')

// Contact person comes from the barangay's own accounts: the center shows that
// person's real name and the phone number stored on their account.
const LEGACY_CONTACT_VALUE = '__saved_name__'
const contactCandidates = ref([])
const savedContactPerson = ref('')
const savedContactNumber = ref('')
const savedContactAccountId = ref('')

const selectedCandidate = computed(
  () => contactCandidates.value.find((candidate) => candidate.user_id === form.contact_person_account),
)
// A center encoded before accounts were linked keeps its typed-in name, shown
// as its own option so it is never silently dropped on save.
const legacyContactPerson = computed(() => {
  if (!savedContactPerson.value) return ''
  if (selectedCandidate.value) return ''
  return savedContactPerson.value
})
const contactNumberDisplay = computed(() => {
  if (selectedCandidate.value) return selectedCandidate.value.contact_number || ''
  if (form.contact_person_account === LEGACY_CONTACT_VALUE) return savedContactNumber.value || ''
  return ''
})

const form = reactive({
  name: '',
  address: '',
  capacity: 0,
  current_occupancy: 0,
  status: 'Active',
  contact_person: '',
  contact_number: '',
  contact_person_account: '',
  photo_url: '',
  latitude: null,
  longitude: null,
})

async function loadContactCandidates() {
  try {
    const response = await evacuationCentersApi.listContactCandidates()
    contactCandidates.value = response.data
  } catch {
    contactCandidates.value = []
  }
}

onMounted(async () => {
  if (isEditMode.value) {
    const response = await evacuationCentersApi.getCenter(route.params.id)
    Object.assign(form, {
      name: response.data.name,
      address: response.data.address,
      capacity: response.data.capacity,
      current_occupancy: response.data.current_occupancy,
      status: response.data.status,
      contact_person: response.data.contact_person || '',
      contact_number: response.data.contact_number || '',
      contact_person_account: response.data.contact_person_account || '',
      photo_url: response.data.photo_url || '',
      latitude: response.data.latitude,
      longitude: response.data.longitude,
    })
    savedContactPerson.value = response.data.contact_person || ''
    savedContactNumber.value = response.data.contact_number || ''
    savedContactAccountId.value = response.data.contact_person_account || ''
    savedPhoto.value = response.data.photo || ''
    photoPreview.value = savedPhoto.value || response.data.photo_url || ''
  }
  await loadContactCandidates()
})

function handlePhotoChange(event) {
  const [file] = event.target.files
  photoError.value = ''
  if (!file) return
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
    photoError.value = 'Choose a PNG, JPG, or WEBP image no larger than 5 MB.'
    event.target.value = ''
    return
  }
  releaseBlobPreview()
  photoFile.value = file
  photoPreview.value = URL.createObjectURL(file)
}

function handleRemovePhoto() {
  releaseBlobPreview()
  photoFile.value = null
  photoError.value = ''
  photoPreview.value = form.photo_url || savedPhoto.value
  // Clear the input so choosing the same file again still fires `change`.
  const input = document.getElementById('center-photo')
  if (input) input.value = ''
}

// Object URLs keep the picked file in memory until they are revoked.
function releaseBlobPreview() {
  if (photoPreview.value.startsWith('blob:')) URL.revokeObjectURL(photoPreview.value)
}

onBeforeUnmount(releaseBlobPreview)

function handlePhotoUrlInput() {
  if (photoFile.value) return // an uploaded file takes priority; ignore URL-driven preview changes
  photoPreview.value = form.photo_url || savedPhoto.value
}

async function handleSubmit() {
  isSaving.value = true
  errorMessage.value = ''
  try {
    // Only send the account link when it actually points at an account; the
    // saved legacy name keeps working until someone picks a real account.
    const body = { ...form }
    if (!body.contact_person_account || body.contact_person_account === LEGACY_CONTACT_VALUE) {
      if (savedContactAccountId.value && !body.contact_person_account) {
        body.contact_person_account = null // unlink the previous account
      } else {
        delete body.contact_person_account
      }
    }

    let payload = body
    if (photoFile.value) {
      payload = new FormData()
      Object.entries(body).forEach(([key, value]) => {
        if (key === 'photo_url') return // uploaded file takes priority; don't send both
        if (key === 'contact_person_account' && !value) return // nothing linked
        if (value === null || value === undefined) return // no map pin yet — leave the fields out
        payload.append(key, value)
      })
      payload.append('photo', photoFile.value)
    }

    if (isEditMode.value) {
      await evacuationCentersApi.updateCenter(route.params.id, payload)
      router.push({ name: 'evacuation-center-detail', params: { id: route.params.id } })
    } else {
      const response = await evacuationCentersApi.createCenter(payload)
      router.push({ name: 'evacuation-center-detail', params: { id: response.data.center_id } })
    }
  } catch (error) {
    const data = error.response?.data
    errorMessage.value = data
      ? Object.entries(data)
          .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
          .join(' | ')
      : 'Failed to save evacuation center.'
  } finally {
    isSaving.value = false
  }
}
</script>
