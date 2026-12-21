<template>
  <div class="mx-auto min-w-0 space-y-6 pb-8" :class="isResident ? 'max-w-3xl' : 'max-w-5xl'">
    <AppPageHeader title="Profile settings" description="Manage your system credentials, contact details, and account security." :breadcrumb="[{ label: 'Dashboard', to: { name: 'dashboard' } }, { label: 'Profile settings' }]" />

    <AppCard v-if="isLoading" class="space-y-5" padding="lg" role="status" aria-label="Loading profile" aria-live="polite">
      <AppSkeleton width="10rem" height="1.5rem" />
      <AppSkeleton height="3rem" />
      <AppSkeleton height="3rem" />
      <AppSkeleton height="3rem" />
    </AppCard>

    <template v-else>
      <div class="grid gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(19rem,0.85fr)]">
        <AppCard as="form" padding="lg" class="space-y-6" @submit.prevent="handleSave">
          <div class="flex flex-wrap items-center gap-4 border-b border-line pb-5">
            <div class="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-full bg-navy-soft text-xl font-bold text-navy">
              <MediaImage v-if="avatarPreview" :src="avatarPreview" alt="Profile picture preview" class="h-full w-full object-cover"><template #fallback>{{ initials }}</template></MediaImage>
              <span v-else>{{ initials }}</span>
            </div>
            <div class="min-w-0">
              <label for="avatar" class="inline-flex min-h-11 cursor-pointer items-center rounded-md border border-line-strong bg-surface px-4 text-sm font-semibold text-ink-secondary transition-colors hover:bg-sunken focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]">Choose profile picture</label>
              <input id="avatar" type="file" accept="image/png,image/jpeg,image/webp" class="sr-only" :aria-describedby="avatarError ? 'avatar-hint avatar-error' : 'avatar-hint'" @change="handleAvatarChange" />
              <p id="avatar-hint" class="mt-1 text-sm text-ink-muted">PNG, JPG, or WEBP. Maximum 5 MB.</p>
              <p v-if="avatarError" id="avatar-error" class="mt-1 text-sm font-medium text-danger" role="alert">{{ avatarError }}</p>
            </div>
          </div>

          <AppInput v-model.trim="form.username" field-id="profile-username" label="Username" autocomplete="username" :disabled="isUsernameLocked" required @input="form.username = sanitizeUsername(form.username)" />
          <AppAlert v-if="isUsernameLocked" tone="ochre">You changed your username on {{ formatDate(usernameChangedAt) }}. You can change it again on {{ formatDate(usernameChangeAvailableAt) }} (once every 30 days).</AppAlert>
          <p v-else class="-mt-4 text-sm text-ink-muted">This is what you sign in with. You can change it once every 30 days.</p>

          <div class="grid gap-4 sm:grid-cols-2">
            <AppInput v-model="form.first_name" field-id="profile-first-name" label="First name" autocomplete="given-name" :disabled="isResident" pattern="[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u00FF\u00D1\u00F1'.\- ]+" maxlength="150" required @input="form.first_name = sanitizeName(form.first_name)" />
            <AppInput v-model="form.last_name" field-id="profile-last-name" label="Last name" autocomplete="family-name" :disabled="isResident" pattern="[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u00FF\u00D1\u00F1'.\- ]+" maxlength="150" required @input="form.last_name = sanitizeName(form.last_name)" />
          </div>
          <p class="-mt-4 text-sm text-ink-muted">{{ isResident ? 'Your name is managed by your barangay secretary. Contact them if it needs to be corrected.' : 'First and last name are required. Use letters with single spaces, hyphens, apostrophes or periods. Repeated spaces or punctuation are not accepted.' }}</p>

          <AppInput v-model="form.email" field-id="profile-email" type="email" label="Email" autocomplete="email" />

          <div>
            <label for="profile-contact-number" class="block text-sm font-semibold text-ink-secondary">Contact number <span class="text-danger" aria-hidden="true">*</span></label>
            <div class="mt-1.5 flex min-w-0 items-stretch">
              <span class="inline-flex shrink-0 items-center rounded-l-md border border-r-0 border-line-strong bg-sunken px-3 text-sm font-semibold text-ink-secondary" aria-hidden="true">+63</span>
              <AppInput v-model="form.contact_number" field-id="profile-contact-number" class="min-w-0 flex-1 !rounded-l-none" type="tel" inputmode="numeric" pattern="[0-9]{10}" maxlength="10" autocomplete="tel" placeholder="9171234567" title="Enter the 10-digit number after +63" aria-describedby="contact-number-hint" required @input="form.contact_number = sanitizeContactNumber(form.contact_number)" />
            </div>
            <p id="contact-number-hint" class="mt-1.5 text-sm leading-relaxed text-ink-muted">Enter exactly 10 digits after +63 (for example +63 917 123 4567). Evacuation centers use this number when your account is chosen as the contact person.</p>
          </div>

          <div class="grid gap-3 sm:grid-cols-2">
            <AppCard padding="sm"><p class="text-sm font-semibold text-ink-muted">Role</p><p class="mt-1 text-base text-ink">{{ profile.role }}</p></AppCard>
            <AppCard padding="sm"><p class="text-sm font-semibold text-ink-muted">Status</p><p class="mt-1 text-base text-ink">{{ profile.status }}</p></AppCard>
          </div>
          <AppAlert v-if="profile.role === 'Barangay Healthworker'" tone="info" role="note"><strong>Assigned purok: {{ profile.assigned_purok || 'Not assigned' }}.</strong> You can update household health details only for households in this purok.</AppAlert>
          <AppAlert v-if="saveMessage" :tone="saveSuccess ? 'ok' : 'danger'" :role="saveSuccess ? 'status' : 'alert'">{{ saveMessage }}</AppAlert>
          <div class="flex justify-end"><AppButton type="submit" :loading="isSaving">{{ isSaving ? 'Saving...' : 'Save changes' }}</AppButton></div>
        </AppCard>

        <AppCard as="section" padding="lg" class="h-fit">
          <h2 class="text-xl font-bold tracking-tight text-ink">Change password</h2>
          <p class="mt-1 text-sm leading-relaxed text-ink-muted">Choose a secure password with at least 10 characters.</p>
          <form class="mt-5 space-y-4" @submit.prevent="handleChangePassword">
            <AppInput v-model="passwordForm.current_password" field-id="profile-current-password" :type="showCurrentPassword ? 'text' : 'password'" label="Current password" autocomplete="current-password" hint="Required to verify your identity before changing your password." required>
              <template #suffix><button type="button" class="flex h-11 w-11 items-center justify-center rounded-md text-ink-muted hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]" :aria-label="showCurrentPassword ? 'Hide current password' : 'Show current password'" @click="showCurrentPassword = !showCurrentPassword"><svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="2.5" /></svg></button></template>
            </AppInput>
            <AppInput v-model="passwordForm.new_password" field-id="profile-new-password" :type="showNewPassword ? 'text' : 'password'" label="New password" autocomplete="new-password" required>
              <template #suffix><button type="button" class="flex h-11 w-11 items-center justify-center rounded-md text-ink-muted hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]" :aria-label="showNewPassword ? 'Hide new password' : 'Show new password'" @click="showNewPassword = !showNewPassword"><svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="2.5" /></svg></button></template>
            </AppInput>
            <div v-if="passwordForm.new_password" class="-mt-2">
              <div class="flex items-center justify-between text-sm"><span class="font-medium text-ink-muted">Password strength</span><span :class="passwordStrength.textClass" class="font-semibold">{{ passwordStrength.label }}</span></div>
              <div class="mt-2 flex gap-1.5" aria-hidden="true"><span v-for="level in 4" :key="level" :class="level <= passwordStrength.score ? passwordStrength.barClass : 'bg-line'" class="h-2 flex-1 rounded-full" /></div>
              <p class="mt-2 text-sm text-ink-muted">Use 10+ characters with uppercase, lowercase, a number, and a symbol.</p>
            </div>
            <AppInput v-model="passwordForm.confirm_password" field-id="profile-confirm-password" :type="showNewPassword ? 'text' : 'password'" label="Confirm new password" autocomplete="new-password" required />
            <AppAlert v-if="passwordMessage" :tone="passwordSuccess ? 'ok' : 'danger'" :role="passwordSuccess ? 'status' : 'alert'">{{ passwordMessage }}</AppAlert>
            <AppButton type="submit" :loading="isChangingPassword">{{ isChangingPassword ? 'Updating...' : 'Change password' }}</AppButton>
          </form>
        </AppCard>
      </div>
    </template>

    <ConfirmActionDialog v-if="showPasswordConfirm" title="Change password?" message="Your current password will be replaced. Use your new password the next time you sign in." confirm-label="Change password" title-id="password-change-confirmation" @cancel="showPasswordConfirm = false" @confirm="confirmPasswordChange" />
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
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
 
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
const originalUsername = ref('')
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
  const checks = [password.length >= 10, /[a-z]/.test(password), /[A-Z]/.test(password), /\d/.test(password), /[^A-Za-z0-9]/.test(password)]
  const score = checks.filter(Boolean).length <= 1 ? 1 : checks.filter(Boolean).length <= 2 ? 2 : checks.filter(Boolean).length <= 3 ? 3 : 4
  const levels = [
    { label: 'Weak', barClass: 'bg-danger', textClass: 'text-danger' },
    { label: 'Fair', barClass: 'bg-ochre', textClass: 'text-ochre-strong' },
    { label: 'Good', barClass: 'bg-info', textClass: 'text-info' },
    { label: 'Strong', barClass: 'bg-ok', textClass: 'text-ok' },
  ]
  return { score, ...levels[score - 1] }
})
 
onMounted(async () => {
  try {
    const data = await authStore.fetchProfile()
    Object.assign(profile, data)
    form.username = data.username
    originalUsername.value = data.username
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
 
const NAME_PATTERN = /^[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u00FF\u00D1\u00F1'\u2019.\- ]+$/
const NAME_LETTER_PATTERN = /[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u00FF\u00D1\u00F1]/
const NAME_SEPARATOR_RUN = /\s{2,}|[.'\u2019\-]{2,}/

// Drop anything that cannot be part of a name as the user types, so a digit
// never lands in the field in the first place.
function sanitizeName(value) {
  return (value || '').replace(/[^A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u00FF\u00D1\u00F1'\u2019.\- ]/g, '')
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
    || /^[ \-'\u2019.]/.test(text)
    || /[-'\u2019]$/.test(text)
    || (text.match(/\./g) || []).length > 2
    || (text.match(/-/g) || []).length > 2
    || (text.match(/['\u2019]/g) || []).length > 2
    || (text.match(/ /g) || []).length > 5
    || (text.match(/[.'\u2019\-]/g) || []).length > 5
    || text.split(/\s+/).some((token) => (
      !NAME_LETTER_PATTERN.test(token)
      || /^[ \-'\u2019.]/.test(token)
      || /[-'\u2019]$/.test(token)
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

  const usernameChanged = form.username.trim() !== originalUsername.value
  const confirmed = await confirmAction({
    title: 'Save profile changes?',
    message: usernameChanged
      ? 'Your profile details will be updated. Note: you can only change your username once every 30 days.'
      : 'Your profile details will be updated.',
    confirmLabel: 'Save changes',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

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
    form.username = response.data.username || form.username.trim()
    originalUsername.value = form.username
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
