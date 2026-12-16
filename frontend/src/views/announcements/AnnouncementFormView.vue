<template>
  <div class="sa-legacy-page min-w-0 sm:min-h-screen sm:bg-slate-50">
    <div class="sa-legacy-page-body w-full min-w-0 p-0 sm:p-6">
      <h1 class="text-2xl font-bold text-slate-800 mb-6">
        {{ isEditMode ? 'Edit Announcement' : 'New Announcement' }}
      </h1>

      <form @submit.prevent="handleSubmit" class="space-y-4 rounded-xl bg-white p-4 shadow-sm sm:p-6">
        <div v-if="isMdrrmo">
          <label class="block text-sm font-medium text-slate-700 mb-1">Barangay</label>
          <select
            v-model="form.barangay"
            required
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="" disabled>Select Barangay</option>
            <option value="all">All Barangays</option>
            <option v-for="b in barangayOptions" :key="b.barangay_id" :value="b.barangay_id">{{ b.name }}</option>
          </select>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Title</label>
          <input
            v-model="form.title"
            type="text"
            required
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Body</label>
          <textarea
            v-model="form.body"
            required
            rows="5"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          ></textarea>
        </div>

        <p class="text-xs leading-relaxed text-slate-500">
          The announcement is posted immediately. Its posting date is recorded automatically, and the Barangay Secretary can archive it when needed.
        </p>

        <label class="sa-tap-inline flex items-center gap-2 text-sm">
          <input type="checkbox" v-model="form.is_public" /> Visible to Residents (public)
        </label>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Image (optional)</label>
          <div class="flex items-center gap-3">
            <label for="announcement-image" class="sa-file-button inline-flex cursor-pointer rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50">
              Choose Image
            </label>
            <input id="announcement-image" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="handleImageChange" />
            <button v-if="imageFile" type="button" @click="handleRemoveImage" class="text-sm text-red-600 hover:text-red-700">
              Remove
            </button>
          </div>
          <p class="mt-1 text-xs text-slate-500">PNG, JPG, or WEBP. Maximum 5 MB.</p>
          <p v-if="imageError" class="mt-1 text-xs text-red-600">{{ imageError }}</p>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Image URL</label>
          <input
            v-model="form.image_url"
            type="url"
            placeholder="https://example.com/announcement.jpg"
            :disabled="!!imageFile"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-slate-100 disabled:text-slate-400"
            @input="handleImageUrlInput"
          />
          <p v-if="imageFile" class="mt-1 text-xs text-slate-500">An uploaded image takes priority — remove it above to use a URL instead.</p>
        </div>

        <div v-if="imagePreview" class="rounded-lg border border-slate-200 p-3">
          <p class="mb-2 text-xs font-medium text-slate-500">Image Preview</p>
          <MediaImage :src="imagePreview" alt="Announcement preview" class="h-40 w-full rounded-lg object-cover" @error="handlePreviewError" />
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-2">Categories</label>
          <div class="flex gap-4 flex-wrap">
            <label v-for="cat in categoryOptions" :key="cat" class="sa-tap-inline flex items-center gap-2 text-sm">
              <input type="checkbox" :value="cat" v-model="selectedCategories" /> {{ cat }}
            </label>
          </div>
        </div>

        <p v-if="errorMessage" class="text-sm text-red-600">{{ errorMessage }}</p>

        <div class="flex gap-3">
          <button
            type="submit"
            :disabled="isSaving"
            class="bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white font-medium rounded-lg px-4 py-2"
          >
            {{ isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Post Announcement' }}
          </button>
          <router-link to="/announcements" class="sa-tap-inline rounded-lg bg-slate-200 px-4 py-2 font-medium text-slate-700 hover:bg-slate-300">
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
import { useAuthStore } from '@/stores/auth'
import MediaImage from '@/components/MediaImage.vue'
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
