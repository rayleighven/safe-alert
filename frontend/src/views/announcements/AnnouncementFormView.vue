<template>
  <div class="min-w-0 space-y-5 pb-6">
    <AppPageHeader
      :title="isEditMode ? 'Edit announcement' : 'New announcement'"
      description="Publish an official update for residents and barangay staff."
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Announcements', to: { name: 'announcements' } }, { label: isEditMode ? 'Edit' : 'New' }]"
    />

      <AppCard as="form" padding="lg" class="space-y-5" @submit.prevent="handleSubmit">
        <div v-if="isMdrrmo">
          <AppSelect v-model="form.barangay" label="Barangay" required>
            <option value="" disabled>Select Barangay</option>
            <option value="all">All Barangays</option>
            <option v-for="b in barangayOptions" :key="b.barangay_id" :value="b.barangay_id">{{ b.name }}</option>
          </AppSelect>
        </div>

        <AppInput v-model="form.title" label="Title" required maxlength="255" />

        <AppTextarea v-model="form.body" label="Body" required rows="5" />

        <p class="text-sm leading-relaxed text-ink-muted">
          The announcement is posted immediately. Its posting date is recorded automatically, and the Barangay Secretary can archive it when needed.
        </p>

        <label class="sa-tap-inline flex items-center gap-2 text-sm text-ink-secondary">
          <input type="checkbox" v-model="form.is_public" /> Visible to Residents (public)
        </label>

        <div>
          <p class="mb-1.5 text-sm font-semibold text-ink">Image (optional)</p>
          <div class="flex items-center gap-3">
            <label for="announcement-image" class="sa-file-button inline-flex min-h-10 cursor-pointer items-center rounded-md border border-line-strong px-3 py-2 text-sm font-semibold text-ink transition-colors hover:bg-sunken focus-within:outline focus-within:outline-2 focus-within:outline-[color:var(--sa-focus)]">
              Choose Image
            </label>
            <input id="announcement-image" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="handleImageChange" />
            <button v-if="imageFile" type="button" @click="handleRemoveImage" class="min-h-10 rounded-md px-3 text-sm font-semibold text-danger hover:bg-danger-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-[color:var(--sa-focus)]">
              Remove
            </button>
          </div>
          <p class="mt-1 text-sm text-ink-muted">PNG, JPG, or WEBP. Maximum 5 MB.</p>
          <AppAlert v-if="imageError" class="mt-2" tone="danger">{{ imageError }}</AppAlert>
        </div>

        <div>
          <AppInput v-model="form.image_url" label="Image URL" type="url" placeholder="https://example.com/announcement.jpg" :disabled="!!imageFile" hint="An uploaded image takes priority. Remove it above to use a URL instead." @input="handleImageUrlInput" />
        </div>

        <AppCard v-if="imagePreview" padding="sm">
          <p class="mb-2 text-sm font-semibold text-ink-muted">Image preview</p>
          <MediaImage :src="imagePreview" alt="Announcement preview" class="h-40 w-full rounded-lg object-cover" @error="handlePreviewError" />
        </AppCard>

        <div>
          <p class="mb-2 text-sm font-semibold text-ink">Categories</p>
          <div class="flex gap-4 flex-wrap">
            <label v-for="cat in categoryOptions" :key="cat" class="sa-tap-inline flex items-center gap-2 text-sm text-ink-secondary">
              <input type="checkbox" :value="cat" v-model="selectedCategories" /> {{ cat }}
            </label>
          </div>
        </div>

        <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

        <div class="flex gap-3">
          <AppButton type="submit" :loading="isSaving" :disabled="isSaving">
            {{ isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Post Announcement' }}
          </AppButton>
          <AppButton to="/announcements" variant="secondary">
            Cancel
          </AppButton>
        </div>
      </AppCard>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import MediaImage from '@/components/MediaImage.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppTextarea from '@/components/ui/AppTextarea.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import * as announcementsApi from '@/services/announcementsApi'
import * as coreApi from '@/services/coreApi'
import { confirmAction } from '@/services/confirm'

const ALL_BARANGAYS = 'all'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const isEditMode = computed(() => !!route.params.id)
const isSaving = ref(false)
const errorMessage = ref('')
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')
const barangayOptions = ref([])

const categoryOptions = ['Advisory', 'Alert', 'Informational', 'Emergency']
const selectedCategories = ref([])
const imageFile = ref(null)
const imagePreview = ref('')
const imageError = ref('')

const form = reactive({
  title: '',
  body: '',
  is_public: true,
  barangay: '',
  image_url: '',
})

onMounted(async () => {
  if (isMdrrmo.value) {
    const response = await coreApi.listBarangays()
    barangayOptions.value = response.data
  }
  if (isEditMode.value) {
    const response = await announcementsApi.getAnnouncement(route.params.id)
    Object.assign(form, {
      title: response.data.title,
      body: response.data.body,
      is_public: response.data.is_public,
      barangay: response.data.barangay || (isMdrrmo.value ? ALL_BARANGAYS : ''),
      image_url: response.data.image_url || '',
    })
    selectedCategories.value = response.data.categories.map((c) => c.category)
    imagePreview.value = response.data.image || response.data.image_url || ''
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
  imagePreview.value = form.image_url || ''
}

function handleImageUrlInput() {
  if (imageFile.value) return // an uploaded file takes priority; ignore URL-driven preview changes
  imagePreview.value = form.image_url || ''
}

function handlePreviewError() {
  if (!imageFile.value) {
    imagePreview.value = ''
  }
}

async function handleSubmit() {
  const isAllBarangays = isMdrrmo.value && form.barangay === ALL_BARANGAYS
  const confirmed = await confirmAction({
    title: isEditMode.value ? 'Save announcement changes?' : 'Post this announcement?',
    message: isAllBarangays
      ? 'This announcement will be posted to all barangays and visible to residents and officials there.'
      : isEditMode.value
        ? 'The updated announcement will replace the current published version.'
        : 'This announcement will be published for the selected barangay.',
    confirmLabel: isEditMode.value ? 'Save changes' : 'Post announcement',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSaving.value = true
  errorMessage.value = ''
  try {
    const basePayload = {
      ...form,
      categories: selectedCategories.value.map((category) => ({ category })),
    }
    if (isMdrrmo.value) {
      basePayload.barangay = isAllBarangays ? null : form.barangay
    } else {
      delete basePayload.barangay // every other role keeps barangay fully server-assigned
    }

    let payload = basePayload
    if (imageFile.value) {
      payload = new FormData()
      Object.entries(basePayload).forEach(([key, value]) => {
        if (key === 'image_url') return // uploaded file takes priority; don't send both
        if (value === null || value === undefined) return
        if (key === 'categories') {
          payload.append(key, JSON.stringify(value))
          return
        }
        payload.append(key, value)
      })
      if (isMdrrmo.value && isAllBarangays) {
        // FormData turns null into the string "null"; tell the API explicitly.
        payload.append('all_barangays', 'true')
      }
      payload.append('image', imageFile.value)
    }

    if (isEditMode.value) {
      await announcementsApi.updateAnnouncement(route.params.id, payload)
    } else {
      await announcementsApi.createAnnouncement(payload)
    }
    router.push({ name: 'announcements' })
  } catch (error) {
    const data = error.response?.data
    errorMessage.value = data
      ? Object.entries(data)
          .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
          .join(' | ')
      : 'Failed to save announcement.'
  } finally {
    isSaving.value = false
  }
}
</script>
