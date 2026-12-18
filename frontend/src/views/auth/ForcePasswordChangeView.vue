<template>
  <AuthCenteredShell>
    <AppCard padding="lg">
      <AppBadge tone="ochre">Account security</AppBadge>
      <h1 class="mt-4 text-2xl font-bold tracking-tight text-ink sm:text-3xl">Choose your own password</h1>
      <p class="mt-2 text-base leading-relaxed text-ink-muted">
        Your account still uses the temporary password issued by your Barangay Secretary. Replace it now to unlock the rest of SAFE-ALERT.
      </p>

      <form class="mt-6 space-y-4" @submit.prevent="handleSubmit">
        <AppInput
          v-model="form.current_password"
          field-id="current-password"
          :type="showPasswords ? 'text' : 'password'"
          label="Temporary password"
          autocomplete="current-password"
          required
        >
          <template #suffix>
            <button type="button" class="flex h-11 w-11 items-center justify-center rounded-md text-ink-muted hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]" :aria-label="showPasswords ? 'Hide passwords' : 'Show passwords'" @click="showPasswords = !showPasswords">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="2.5" /></svg>
            </button>
          </template>
        </AppInput>

        <AppInput v-model="form.new_password" field-id="new-password" :type="showPasswords ? 'text' : 'password'" label="New password" autocomplete="new-password" required />
        <div v-if="form.new_password" class="-mt-2">
          <div class="flex items-center justify-between text-sm">
            <span class="font-medium text-ink-muted">Password strength</span>
            <span :class="passwordStrength.textClass" class="font-semibold">{{ passwordStrength.label }}</span>
          </div>
          <div class="mt-2 flex gap-1.5" aria-hidden="true">
            <span v-for="level in 4" :key="level" :class="level <= passwordStrength.score ? passwordStrength.barClass : 'bg-line'" class="h-2 flex-1 rounded-full" />
          </div>
          <p class="mt-2 text-sm text-ink-muted">Use 10+ characters with uppercase, lowercase, a number, and a symbol.</p>
        </div>
        <AppInput v-model="form.confirm_password" field-id="confirm-password" :type="showPasswords ? 'text' : 'password'" label="Confirm new password" autocomplete="new-password" required />

        <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>
        <AppAlert v-if="successMessage" tone="ok" role="status">{{ successMessage }}</AppAlert>
        <AppButton type="submit" block :disabled="!!successMessage" :loading="isSubmitting">
          {{ isSubmitting ? 'Saving...' : 'Set new password' }}
        </AppButton>
      </form>
      <AppButton type="button" variant="ghost" class="mt-3" @click="signOut">Sign out instead</AppButton>
    </AppCard>
  </AuthCenteredShell>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as authApi from '@/services/authApi'
import { getPostSignOutRoute } from '@/services/rememberedSignIn'
import { useAuthStore } from '@/stores/auth'
import AuthCenteredShell from '@/components/auth/AuthCenteredShell.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppInput from '@/components/ui/AppInput.vue'

const authStore = useAuthStore()
const router = useRouter()

const form = reactive({ current_password: '', new_password: '', confirm_password: '' })
const showPasswords = ref(false)
const isSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

const passwordStrength = computed(() => {
  const password = form.new_password
  if (!password) return { score: 0, label: '', barClass: '', textClass: '' }
  const checks = [password.length >= 10, /[a-z]/.test(password), /[A-Z]/.test(password), /\d/.test(password), /[^A-Za-z0-9]/.test(password)]
  const passed = checks.filter(Boolean).length
  const score = passed <= 1 ? 1 : passed <= 2 ? 2 : passed <= 3 ? 3 : 4
  const levels = [
    { label: 'Weak', barClass: 'bg-danger', textClass: 'text-danger' },
    { label: 'Fair', barClass: 'bg-ochre', textClass: 'text-ochre-strong' },
    { label: 'Good', barClass: 'bg-info', textClass: 'text-info' },
    { label: 'Strong', barClass: 'bg-ok', textClass: 'text-ok' },
  ]
  return { score, ...levels[score - 1] }
})

onMounted(() => {
  // Nothing to do here unless the account is actually pending a change.
  if (!authStore.mustChangePassword) {
    router.replace({ name: 'dashboard' })
  }
})

function accessAreaFor(user) {
  if (!user) return ''
  return user.role === 'MDRRMO Officer' ? 'MDRRMO' : (user.barangay_name || '')
}

async function handleSubmit() {
  errorMessage.value = ''
  if (form.new_password !== form.confirm_password) {
    errorMessage.value = 'The new passwords do not match.'
    return
  }
  isSubmitting.value = true
  try {
    await authApi.changePassword(form.current_password, form.new_password, form.confirm_password)
    const accessArea = accessAreaFor(authStore.user)
    successMessage.value = 'Password saved. Sign in with your new password.'
    // The backend revokes every refresh token on password change; clear the
    // local session right away instead of leaving a short-lived access token.
    authStore.clearSession()
    window.setTimeout(() => {
      router.replace({ name: 'login', query: accessArea ? { access: accessArea } : {} })
    }, 1200)
  } catch (error) {
    const data = error.response?.data
    errorMessage.value = data && typeof data === 'object'
      ? Object.values(data).flat().join(' ')
      : 'Unable to change the password. Please try again.'
  } finally {
    isSubmitting.value = false
  }
}

async function signOut() {
  await authStore.logout()
  router.replace(getPostSignOutRoute())
}
</script>
