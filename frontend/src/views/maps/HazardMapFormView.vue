<template>
  <div class="sa-legacy-page min-w-0 sm:min-h-screen sm:bg-slate-50">
    <div class="sa-legacy-page-body w-full min-w-0 p-0 sm:p-6">
      <h1 class="text-2xl font-bold text-slate-800 mb-6">
        {{ isEditMode ? 'Edit Hazard Map Reference' : 'New Hazard Map Reference' }}
      </h1>

      <form @submit.prevent="handleSubmit" class="space-y-4 rounded-xl bg-white p-4 shadow-sm sm:p-6">
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Map Title</label>
          <input
            v-model="form.map_title"
            type="text"
            required
            placeholder="e.g. Baclayon Flood Hazard Map"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="block text-sm font-medium text-slate-700 mb-1">Hazard Type</label>
            <select
              v-model="form.hazard_type"
              required
              class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="" disabled>Select</option>
              <option value="Flood">Flood</option>
              <option value="Storm Surge">Storm Surge</option>
              <option value="Landslide">Landslide</option>
              <option value="Earthquake">Earthquake</option>
              <option value="Other">Other</option>
            </select>
          </div>
          <div>
            <label class="block text-sm font-medium text-slate-700 mb-1">Source</label>
            <input
              v-model="form.source"
              type="text"
              required
              placeholder="e.g. PHIVOLCS, Barangay DRRM plan"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Map Image</label>
          <div class="flex items-center gap-3">
            <label for="map-image" class="sa-file-button inline-flex cursor-pointer rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50">
              Choose Image
            </label>
            <input id="map-image" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="handleImageChange" />
            <button v-if="imageFile" type="button" @click="handleRemoveImage" class="text-sm text-red-600 hover:text-red-700">
              Remove
            </button>
          </div>
          <p class="mt-1 text-xs text-slate-500">PNG, JPG, or WEBP. Maximum 5 MB.</p>
          <p v-if="imageError" class="mt-1 text-xs text-red-600">{{ imageError }}</p>
        </div>

        <div v-if="imagePreview" class="rounded-lg border border-slate-200 p-3">
          <p class="mb-2 text-xs font-medium text-slate-500">Image Preview</p>
          <MediaImage :src="imagePreview" alt="Hazard map preview" class="h-40 w-full rounded-lg object-cover" @error="handlePreviewError" />
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Map URL{{ mapUrlRequired ? '' : ' (optional)' }}</label>
          <input
            v-model="form.map_url"
            type="url"
            :required="mapUrlRequired"
            placeholder="https://noah.up.edu.ph/..."
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <p class="mt-1 text-xs text-slate-500">Provide a map URL or upload an image.</p>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Description (optional)</label>
          <textarea
            v-model="form.description"
            rows="3"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          ></textarea>
        </div>

        <p v-if="errorMessage" class="text-sm text-red-600">{{ errorMessage }}</p>

        <div class="flex gap-3">
          <button
            type="submit"
            :disabled="isSaving"
            class="bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white font-medium rounded-lg px-4 py-2"
          >
            {{ isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Add Map Reference' }}
          </button>
          <router-link to="/hazard-maps" class="sa-tap-inline rounded-lg bg-slate-200 px-4 py-2 font-medium text-slate-700 hover:bg-slate-300">
            Cancel
          </router-link>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MediaImage from '@/components/MediaImage.vue'
import * as mapsApi from '@/services/mapsApi'
import { confirmAction } from '@/services/confirm'

const route = useRoute()
const router = useRouter()

const isEditMode = computed(() => !!route.params.id)
const isSaving = ref(false)
const errorMessage = ref('')
const imageFile = ref(null)
const imagePreview = ref('')
const imageError = ref('')

const form = reactive({
  map_title: '',
  hazard_type: '',
  source: '',
  map_url: '',
  description: '',
})

// A map needs something to show: an uploaded image makes the URL optional.
const mapUrlRequired = computed(() => !imagePreview.value)

onMounted(async () => {
  if (isEditMode.value) {
    const response = await mapsApi.getHazardMap(route.params.id)
    Object.assign(form, {
      map_title: response.data.map_title,
      hazard_type: response.data.hazard_type,
      source: response.data.source,
      map_url: response.data.map_url,
      description: response.data.description || '',
    })
    imagePreview.value = response.data.map_image || ''
  }
})

function handleImageChange(event) {
  const [file] = event.target.files
  imageError.value = ''
  if (!file) return
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
    imageError.value = 'Choose a PNG, JPG, or WEBP image no larger than 5 MB.'
    event.target.value = ''
    return
  }
  imageFile.value = file
  imagePreview.value = URL.createObjectURL(file)
}

function handleRemoveImage() {
  imageFile.value = null
  imageError.value = ''
  imagePreview.value = ''
}

function handlePreviewError() {
  if (!imageFile.value) {
    imagePreview.value = ''
  }
}

async function handleSubmit() {
  const confirmed = await confirmAction({
    title: isEditMode.value ? 'Save hazard map changes?' : 'Add this hazard map?',
    message: isEditMode.value
      ? 'The hazard map reference will be updated with these changes.'
      : 'This hazard map reference will be added to the barangay records.',
    confirmLabel: isEditMode.value ? 'Save changes' : 'Add map',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSaving.value = true
  errorMessage.value = ''
  try {
    let payload = form
    if (imageFile.value) {
      payload = new FormData()
      Object.entries(form).forEach(([key, value]) => {
        payload.append(key, value ?? '')
      })
      payload.append('map_image', imageFile.value)
    }

    if (isEditMode.value) {
      await mapsApi.updateHazardMap(route.params.id, payload)
    } else {
      await mapsApi.createHazardMap(payload)
    }
    router.push({ name: 'hazard-maps' })
  } catch (error) {
    const data = error.response?.data
    errorMessage.value = data
      ? Object.entries(data)
          .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
          .join(' | ')
      : 'Failed to save hazard map reference.'
  } finally {
    isSaving.value = false
  }
}
</script>
