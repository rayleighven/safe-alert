<template>
  <div class="min-w-0 space-y-5 pb-6">
      <AppPageHeader :title="isEditMode ? 'Edit hazard map reference' : 'New hazard map reference'" description="Maintain a clearly sourced hazard map record for the barangay." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Hazard Maps', to: { name: 'hazard-maps' } }, { label: isEditMode ? 'Edit' : 'New' }]" />

      <AppCard as="form" padding="lg" class="space-y-5" @submit.prevent="handleSubmit">
        <AppInput v-model="form.map_title" label="Map title" required maxlength="255" placeholder="e.g. Baclayon Flood Hazard Map" />

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <AppSelect v-model="form.hazard_type" label="Hazard type" required>
              <option value="" disabled>Select</option>
              <option value="Flood">Flood</option>
              <option value="Storm Surge">Storm Surge</option>
              <option value="Landslide">Landslide</option>
              <option value="Earthquake">Earthquake</option>
              <option value="Other">Other</option>
            </AppSelect>
          <AppInput v-model="form.source" label="Source" required placeholder="e.g. PHIVOLCS, Barangay DRRM plan" />
        </div>

        <div>
          <p class="mb-1.5 text-sm font-semibold text-ink">Map image</p>
          <div class="flex items-center gap-3">
            <label for="map-image" class="sa-file-button inline-flex min-h-10 cursor-pointer items-center rounded-md border border-line-strong px-3 py-2 text-sm font-semibold text-ink-secondary transition-colors hover:bg-sunken focus-within:outline focus-within:outline-2 focus-within:outline-[color:var(--sa-focus)]">
              Choose Image
            </label>
            <input id="map-image" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="handleImageChange" />
            <AppButton v-if="imageFile" type="button" variant="ghost" size="sm" @click="handleRemoveImage">
              Remove
            </AppButton>
          </div>
          <p class="mt-1 text-sm text-ink-muted">PNG, JPG, or WEBP. Maximum 5 MB.</p>
          <AppAlert v-if="imageError" class="mt-2" tone="danger">{{ imageError }}</AppAlert>
        </div>

        <AppCard v-if="imagePreview" padding="sm">
          <p class="mb-2 text-sm font-semibold text-ink-muted">Image preview</p>
          <MediaImage :src="imagePreview" alt="Hazard map preview" class="h-40 w-full rounded-lg object-cover" @error="handlePreviewError" />
        </AppCard>

        <AppInput v-model="form.map_url" label="Map URL" type="url" :required="mapUrlRequired" placeholder="https://noah.up.edu.ph/..." hint="Provide a map URL or upload an image." />

        <AppTextarea v-model="form.description" label="Description (optional)" rows="3" />

        <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

        <div class="flex gap-3">
          <AppButton type="submit" :disabled="isSaving" :loading="isSaving">
            {{ isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Add Map Reference' }}
          </AppButton>
          <AppButton to="/hazard-maps" variant="secondary">
            Cancel
          </AppButton>
        </div>
      </AppCard>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MediaImage from '@/components/MediaImage.vue'
import * as mapsApi from '@/services/mapsApi'
import { confirmAction } from '@/services/confirm'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppTextarea from '@/components/ui/AppTextarea.vue'
import AppAlert from '@/components/ui/AppAlert.vue'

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
