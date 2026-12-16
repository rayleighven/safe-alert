<template>
  <div class="min-w-0 space-y-6 pb-6" :class="isResident ? 'resident-account mx-auto w-full max-w-2xl' : 'w-full'">
    <header class="space-y-3">
      <nav class="flex items-center gap-2 text-xs font-semibold text-slate-500" aria-label="Breadcrumb">
        <router-link :to="{ name: 'dashboard' }" class="transition-colors hover:text-blue-600">SAFE-ALERT</router-link>
        <span class="text-slate-300" aria-hidden="true">/</span>
        <span class="text-slate-800">Profile Settings</span>
      </nav>
      <div>
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Profile Settings</h1>
        <p class="mt-1 text-sm font-medium text-slate-500">Manage your system credentials, contact details, and account security.</p>
      </div>
    </header>

    <div v-if="isLoading" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center text-xs text-slate-500 shadow-card">Loading profile...</div>

    <form v-else @submit.prevent="handleSave" class="space-y-5 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-card sm:p-6">
      <div class="flex flex-wrap items-center gap-4 border-b border-slate-100 pb-5">
        <div class="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-full bg-blue-100 text-xl font-bold text-blue-700">
          <MediaImage v-if="avatarPreview" :src="avatarPreview" alt="Profile picture preview" class="h-full w-full object-cover"><template #fallback>{{ initials }}</template></MediaImage>
          <span v-else>{{ initials }}</span>
        </div>
        <div>
          <label for="avatar" class="sa-file-button inline-flex cursor-pointer rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50">
            Choose profile picture
          </label>
          <input id="avatar" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" @change="handleAvatarChange" />
          <p class="mt-1 text-xs text-slate-500">PNG, JPG, or WEBP. Maximum 5 MB.</p>
          <p v-if="avatarError" class="mt-1 text-xs text-red-600">{{ avatarError }}</p>
        </div>
      </div>

      <div>
        <label class="block text-sm font-medium text-slate-700 mb-1" for="profile-username">Username</label>
        <input
          id="profile-username"
          v-model.trim="form.username"
          type="text"
          required
          autocomplete="username"
          :disabled="isUsernameLocked"
          class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-500"
          @input="form.username = sanitizeUsername(form.username)"
        />
        <p v-if="isUsernameLocked" class="mt-1 text-xs text-amber-700">
          You changed your username on {{ formatDate(usernameChangedAt) }}. You can change it again on
          {{ formatDate(usernameChangeAvailableAt) }} (once every 30 days).
        </p>
        <p v-else class="mt-1 text-xs text-slate-500">
          This is what you sign in with. You can change it once every 30 days.
        </p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1" for="profile-first-name">First Name</label>
          <input
            id="profile-first-name"
            v-model="form.first_name"
            type="text"
            required
            autocomplete="given-name"
            :disabled="isResident"
            pattern="[A-Za-zÀ-ÖØ-öø-ÿÑñ'.\- ]+"
            maxlength="150"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            @input="form.first_name = sanitizeName(form.first_name)"
          />
        </div>
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1" for="profile-last-name">Last Name</label>
          <input
            id="profile-last-name"
            v-model="form.last_name"
            type="text"
            required
            autocomplete="family-name"
            :disabled="isResident"
            pattern="[A-Za-zÀ-ÖØ-öø-ÿÑñ'.\- ]+"
            maxlength="150"
            class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
            @input="form.last_name = sanitizeName(form.last_name)"
          />
        </div>
      </div>
      <p v-if="isResident" class="text-xs text-slate-500">
        Your name is managed by your barangay secretary. Contact them if it needs to be corrected.
      </p>
      <p v-else class="text-xs text-slate-500">
        First and last name are required. Use letters with single spaces, hyphens, apostrophes or periods.
        Names made only of punctuation, or with repeated spaces or punctuation, are not accepted.
      </p>
 
      <div>
        <label class="block text-sm font-medium text-slate-700 mb-1">Email</label>
        <input
          v-model="form.email"
          type="email"
          class="w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      </div>
 
      <div>
        <label class="block text-sm font-medium text-slate-700 mb-1" for="profile-contact-number">Contact Number <span class="text-red-600">*</span></label>
        <div class="flex overflow-hidden rounded-lg border border-slate-300 bg-white focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500">
          <span class="inline-flex items-center border-r border-slate-200 bg-slate-50 px-3 text-sm font-semibold text-slate-600" aria-hidden="true">+63</span>
          <input
            id="profile-contact-number"
            v-model="form.contact_number"
            type="tel"
            inputmode="numeric"
            required
            pattern="[0-9]{10}"
            maxlength="10"
            autocomplete="tel"
            placeholder="9171234567"
            title="Enter the 10-digit number after +63"
            class="w-full border-0 px-3 py-2 focus:outline-none"
            @input="form.contact_number = sanitizeContactNumber(form.contact_number)"
          />
        </div>
        <p class="mt-1 text-xs text-slate-500">
          Required — enter exactly 10 digits after +63 (for example +63 917 123 4567). Evacuation centers use this number when your account is chosen as the center's contact person.
        </p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm text-slate-500">
        <div>
          <span class="block font-medium text-slate-700">Role</span>
          {{ profile.role }}
        </div>
        <div>
          <span class="block font-medium text-slate-700">Status</span>
          {{ profile.status }}
        </div>
      </div>

      <div v-if="profile.role === 'Barangay Healthworker'" class="rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm">
        <span class="block font-medium text-slate-700">Assigned purok</span>
        <p class="mt-0.5 font-semibold text-blue-900">{{ profile.assigned_purok || 'Not assigned' }}</p>
        <p class="mt-1 text-xs text-slate-600">
          You can update household health details only for households in this purok.
        </p>
      </div>
 
      <p v-if="saveMessage" :class="saveSuccess ? 'text-green-600' : 'text-red-600'" class="text-sm">
        {{ saveMessage }}
      </p>
 
      <button
        type="submit"
        :disabled="isSaving"
        class="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700 disabled:bg-blue-300 sm:text-xs"
      >
        {{ isSaving ? 'Saving...' : 'Save Changes' }}
      </button>
    </form>
 
    <div class="mt-6 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-card sm:p-6">
      <h2 class="text-base font-bold text-slate-900 mb-1">Change Password</h2>
      <p class="text-xs text-slate-500 mb-5">Ensure your account uses a secure password with numbers and symbols.</p>
      <form @submit.prevent="handleChangePassword" class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Current password <span class="text-red-600">*</span></label>
          <div class="relative">
            <input
              v-model="passwordForm.current_password"
              :type="showCurrentPassword ? 'text' : 'password'"
              required
              autocomplete="current-password"
              placeholder="Enter your current password"
              class="w-full rounded-lg border border-slate-300 py-2 pl-3 pr-11 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <button type="button" class="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-600" :aria-label="showCurrentPassword ? 'Hide current password' : 'Show current password'" @click="showCurrentPassword = !showCurrentPassword">
              <svg v-if="showCurrentPassword" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m3 3 18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 4.2A10.8 10.8 0 0 1 12 4c5 0 8.3 4.1 9.5 6-0.5.8-1.3 2-2.4 3.1M6.2 6.2C4.7 7.4 3.6 9 2.5 10c1.2 1.9 4.5 6 9.5 6 1.1 0 2.1-.2 3-.5" /></svg>
              <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="2.5" /></svg>
            </button>
          </div>
          <p class="mt-1 text-xs text-slate-500">Required to verify your identity before changing your password.</p>
        </div>
        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">New Password</label>
          <div class="relative">
            <input
              v-model="passwordForm.new_password"
              :type="showNewPassword ? 'text' : 'password'"
              required
              autocomplete="new-password"
              placeholder="Enter a new password"
              class="w-full rounded-lg border border-slate-300 py-2 pl-3 pr-11 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <button type="button" class="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-600" :aria-label="showNewPassword ? 'Hide new password' : 'Show new password'" @click="showNewPassword = !showNewPassword">
              <svg v-if="showNewPassword" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m3 3 18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 4.2A10.8 10.8 0 0 1 12 4c5 0 8.3 4.1 9.5 6-0.5.8-1.3 2-2.4 3.1M6.2 6.2C4.7 7.4 3.6 9 2.5 10c1.2 1.9 4.5 6 9.5 6 1.1 0 2.1-.2 3-.5" /></svg>
              <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="2.5" /></svg>
            </button>
          </div>
          <div v-if="passwordForm.new_password" class="mt-3">
            <div class="flex items-center justify-between text-xs">
              <span class="font-medium text-slate-600">Password strength</span>
              <span :class="passwordStrength.textClass" class="font-semibold">{{ passwordStrength.label }}</span>
            </div>
            <div class="mt-1.5 flex gap-1" aria-hidden="true">
              <span v-for="level in 4" :key="level" :class="level <= passwordStrength.score ? passwordStrength.barClass : 'bg-slate-200'" class="h-1.5 flex-1 rounded-full" />
            </div>
            <p class="mt-2 text-xs text-slate-500">Use 12+ characters with uppercase, lowercase, a number, and a symbol.</p>
          </div>
        </div>

        <div>
          <label class="block text-sm font-medium text-slate-700 mb-1">Confirm New Password</label>
          <div class="relative">
            <input
              v-model="passwordForm.confirm_password"
              :type="showNewPassword ? 'text' : 'password'"
              required
              autocomplete="new-password"
              placeholder="Re-enter your new password"
              class="w-full rounded-lg border border-slate-300 py-2 pl-3 pr-11 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        <p v-if="passwordMessage" :class="passwordSuccess ? 'text-green-600' : 'text-red-600'" class="text-sm">
          {{ passwordMessage }}
        </p>
 
        <button
          type="submit"
          :disabled="isChangingPassword"
          class="bg-slate-700 hover:bg-slate-800 disabled:bg-slate-400 text-white font-medium rounded-lg px-4 py-2 transition-colors"
        >
          {{ isChangingPassword ? 'Updating...' : 'Change Password' }}
        </button>
      </form>
    </div>
    <ConfirmActionDialog
      v-if="showPasswordConfirm"
      title="Change password?"
      message="Your current password will be replaced. Use your new password the next time you sign in."
      confirm-label="Change password"
      title-id="password-change-confirmation"
      @cancel="showPasswordConfirm = false"
      @confirm="confirmPasswordChange"
    />
  </div>
</template>
 
<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as authApi from '@/services/authApi'
import { confirmAction } from '@/services/confirm'
import { useAuthStore } from '@/stores/auth'
import ConfirmActionDialog from '@/components/ConfirmActionDialog.vue'
import MediaImage from '@/components/MediaImage.vue'
 
const authStore = useAuthStore()
const isResident = computed(() => authStore.user?.role === 'Resident')
const router = useRouter()
 
const isLoading = ref(true)
const isSaving = ref(false)
const isChangingPassword = ref(false)
const saveMessage = ref('')
const saveSuccess = ref(false)
const passwordMessage = ref('')
const passwordSuccess = ref(false)
const avatarFile = ref(null)
const avatarPreview = ref('')
const avatarError = ref('')
const showPasswordConfirm = ref(false)
const showCurrentPassword = ref(false)
const showNewPassword = ref(false)
 
const profile = reactive({ role: '', status: '', assigned_purok: '' })
const form = reactive({ username: '', first_name: '', last_name: '', email: '', contact_number: '' })
// A username can be changed once every 30 days; the server decides when.
const usernameChangedAt = ref(null)
const usernameChangeAvailableAt = ref(null)
const isUsernameLocked = computed(
  () => Boolean(usernameChangeAvailableAt.value) && new Date(usernameChangeAvailableAt.value) > new Date(),
)
const passwordForm = reactive({ current_password: '', new_password: '', confirm_password: '' })

const initials = computed(() => `${form.first_name?.[0] || ''}${form.last_name?.[0] || ''}`.toUpperCase() || 'U')
const passwordStrength = computed(() => {
  const password = passwordForm.new_password
  if (!password) return { score: 0, label: '', barClass: '', textClass: '' }
  const checks = [password.length >= 12, /[a-z]/.test(password), /[A-Z]/.test(password), /\d/.test(password), /[^A-Za-z0-9]/.test(password)]
  const score = checks.filter(Boolean).length <= 1 ? 1 : checks.filter(Boolean).length <= 2 ? 2 : checks.filter(Boolean).length <= 3 ? 3 : 4
  const levels = [
    { label: 'Weak', barClass: 'bg-red-500', textClass: 'text-red-600' },
    { label: 'Fair', barClass: 'bg-amber-500', textClass: 'text-amber-600' },
    { label: 'Good', barClass: 'bg-blue-500', textClass: 'text-blue-600' },
    { label: 'Strong', barClass: 'bg-emerald-500', textClass: 'text-emerald-600' },
  ]
  return { score, ...levels[score - 1] }
})
 
onMounted(async () => {
  try {
    const data = await authStore.fetchProfile()
    Object.assign(profile, data)
    form.username = data.username
    usernameChangedAt.value = data.username_changed_at || null
    usernameChangeAvailableAt.value = data.username_change_available_at || null
    form.first_name = data.first_name
    form.last_name = data.last_name
    form.email = data.email
    form.contact_number = localContactNumber(data.contact_number)
    avatarPreview.value = data.avatar || ''
  } finally {
    isLoading.value = false
  }
})
 
const NAME_PATTERN = /^[A-Za-zÀ-ÖØ-öø-ÿÑñ'’.\- ]+$/
const NAME_LETTER_PATTERN = /[A-Za-zÀ-ÖØ-öø-ÿÑñ]/
const NAME_SEPARATOR_RUN = /\s{2,}|[.'’\-]{2,}/

// Drop anything that cannot be part of a name as the user types, so a digit
// never lands in the field in the first place.
function sanitizeName(value) {
  return (value || '').replace(/[^A-Za-zÀ-ÖØ-öø-ÿÑñ'’.\- ]/g, '')
}

// The profile field shows a fixed +63 prefix and accepts only the 10 digits
// after it. Older records may store 0917... or +63917...; both are normalised
// to the 10-digit local part for editing.
function localContactNumber(value) {
  let digits = (value || '').replace(/\D/g, '')
  if (digits.startsWith('63') && digits.length === 12) digits = digits.slice(2)
  else if (digits.startsWith('0') && digits.length === 11) digits = digits.slice(1)
  return digits.slice(0, 10)
}

function sanitizeContactNumber(value) {
  return (value || '').replace(/\D/g, '').slice(0, 10)
}

function contactNumberError(value) {
  if (!(value || '').trim()) return 'Contact number is required.'
  if (!/^\d{10}$/.test(value)) return 'Enter exactly 10 digits after +63.'
  return ''
}

// Django usernames: letters, digits and @ . + - _ only.
function sanitizeUsername(value) {
  return (value || '').replace(/[^A-Za-z0-9@.+\-_]/g, '')
}

function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' })
}

function nameError(value, label) {
  const text = (value || '').trim()
  if (!text) return `${label} cannot be empty.`
  if (/\d/.test(text)) return `${label} cannot contain numbers.`
  if (!NAME_PATTERN.test(text)) return `${label} may only contain letters, spaces, hyphens, apostrophes and periods.`
  if (
    !NAME_LETTER_PATTERN.test(text)
    || NAME_SEPARATOR_RUN.test(text)
    || /^[ \-'’.]/.test(text)
    || /[-'’]$/.test(text)
    || (text.match(/\./g) || []).length > 2
    || (text.match(/-/g) || []).length > 2
    || (text.match(/['’]/g) || []).length > 2
    || (text.match(/ /g) || []).length > 5
    || (text.match(/[.'’\-]/g) || []).length > 5
    || text.split(/\s+/).some((token) => (
      !NAME_LETTER_PATTERN.test(token)
      || /^[ \-'’.]/.test(token)
      || /[-'’]$/.test(token)
    ))
  ) {
    return `${label} must contain letters and cannot use repeated or excessive spaces, hyphens, apostrophes or periods.`
  }
  return ''
}

async function handleSave() {
  saveMessage.value = ''
  const validationError = isResident.value ? '' : (nameError(form.first_name, 'First name') || nameError(form.last_name, 'Last name'))
  if (validationError) {
    saveSuccess.value = false
    saveMessage.value = validationError
    return
  }
  const contactError = contactNumberError(form.contact_number)
  if (contactError) {
    saveSuccess.value = false
    saveMessage.value = contactError
    return
  }

  if (!isResident.value) {
    const confirmed = await confirmAction({
      title: 'Save profile changes?',
      message: 'Your profile details will be updated.',
      confirmLabel: 'Save changes',
      confirmVariant: 'primary',
    })
    if (!confirmed) return
  }

  isSaving.value = true
  try {
    const payload = new FormData()
    payload.append('username', form.username.trim())
    if (!isResident.value) {
      payload.append('first_name', form.first_name.trim())
      payload.append('last_name', form.last_name.trim())
    }
    payload.append('email', (form.email || '').trim())
    payload.append('contact_number', `+63${form.contact_number.replace(/\D/g, '')}`)
    if (avatarFile.value) payload.append('avatar', avatarFile.value)
    const response = await authApi.updateProfile(payload)
    avatarPreview.value = response.data.avatar || avatarPreview.value
    authStore.updateUser(response.data)
    usernameChangedAt.value = response.data.username_changed_at || usernameChangedAt.value
    usernameChangeAvailableAt.value = response.data.username_change_available_at || usernameChangeAvailableAt.value
    avatarFile.value = null
    saveSuccess.value = true
    saveMessage.value = 'Profile updated successfully.'
  } catch (error) {
    const data = error.response?.data
    saveSuccess.value = false
    saveMessage.value = data
      ? Object.entries(data)
          .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
          .join(' | ')
      : 'Failed to update profile. Please check your input.'
  } finally {
    isSaving.value = false
  }
}

function handleAvatarChange(event) {
  const [file] = event.target.files
  avatarError.value = ''
  if (!file) return
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
    avatarError.value = 'Choose a PNG, JPG, or WEBP image no larger than 5 MB.'
    event.target.value = ''
    return
  }
  avatarFile.value = file
  avatarPreview.value = URL.createObjectURL(file)
}
 
async function handleChangePassword() {
  if (passwordForm.new_password !== passwordForm.confirm_password) {
    passwordSuccess.value = false
    passwordMessage.value = 'Passwords do not match.'
    return
  }
  passwordMessage.value = ''
  showPasswordConfirm.value = true
}

async function confirmPasswordChange() {
  showPasswordConfirm.value = false
  isChangingPassword.value = true
  passwordMessage.value = ''
  try {
    await authApi.changePassword(passwordForm.current_password, passwordForm.new_password, passwordForm.confirm_password)
    passwordSuccess.value = true
    passwordMessage.value = 'Password changed. Please sign in again.'
    passwordForm.current_password = ''
    passwordForm.new_password = ''
    passwordForm.confirm_password = ''
    showCurrentPassword.value = false
    showNewPassword.value = false
    // The backend revokes every refresh token after a password change. Clear
    // browser-held tokens immediately rather than leaving a short-lived access
    // token usable in this tab.
    authStore.clearSession()
    window.setTimeout(() => router.replace({ name: 'login' }), 1200)
  } catch (error) {
    passwordSuccess.value = false
    passwordMessage.value =
      (error.response?.data?.current_password && error.response.data.current_password[0]) ||
      (error.response?.data?.new_password && error.response.data.new_password[0]) ||
      (error.response?.data?.confirm_password && error.response.data.confirm_password[0]) ||
      'Failed to change password.'
  } finally {
    isChangingPassword.value = false
  }
}
</script>

<style scoped>
/*
 * Resident-only presentation layer. The staff profile form keeps its existing
 * appearance because these rules only apply when `.resident-account` is present.
 */
.resident-account :deep(h1) {
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--sa-ink);
}
.resident-account :deep(label) {
  font-weight: 600;
  color: var(--sa-ink-secondary);
}
.resident-account :deep(input),
.resident-account :deep(select),
.resident-account :deep(textarea) {
  min-height: 48px;
  border-radius: 8px;
  border-color: var(--sa-line-strong);
  font-size: 16px;
}
.resident-account :deep(input:disabled) {
  background-color: var(--sa-sunken);
  color: var(--sa-ink-muted);
  cursor: not-allowed;
}
.resident-account :deep(button[type='submit']) {
  background-color: var(--sa-navy);
  border-radius: 8px;
  min-height: 48px;
  font-size: 15px;
}
.resident-account :deep(button[type='submit']:hover) {
  background-color: var(--sa-navy-strong);
}
</style>
