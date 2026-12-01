<template>
  <main class="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10">
    <section class="w-full max-w-lg">
      <div class="mb-5 flex items-center gap-3">
        <img :src="safeAlertLogo" alt="" class="h-10 w-10 rounded-lg object-contain" />
        <div>
          <p class="text-xs font-bold uppercase tracking-[0.18em] text-blue-700">SAFE-ALERT</p>
          <p class="text-xs font-medium text-slate-500">Baclayon, Bohol</p>
        </div>
      </div>

      <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div class="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-50 text-amber-700 ring-1 ring-amber-100" aria-hidden="true">
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="10" width="16" height="10" rx="2" /><path stroke-linecap="round" d="M8 10V7a4 4 0 0 1 8 0v3" /></svg>
        </div>
        <h1 class="mt-4 text-xl font-extrabold tracking-tight text-slate-900 sm:text-2xl">Choose your own password</h1>
        <p class="mt-2 text-sm leading-6 text-slate-600">
          Your account still uses the temporary password issued by your Barangay Secretary.
          Replace it now to unlock the rest of SAFE-ALERT.
        </p>

        <form class="mt-6 space-y-4" @submit.prevent="handleSubmit">
          <div>
            <label for="current-password" class="mb-1 block text-sm font-medium text-slate-700">Temporary password <span class="text-red-600">*</span></label>
            <div class="relative">
              <input
                id="current-password"
                v-model="form.current_password"
                :type="showPasswords ? 'text' : 'password'"
                required
                autocomplete="current-password"
                class="w-full rounded-lg border border-slate-300 py-2 pl-3 pr-11 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
              <button type="button" class="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-600" :aria-label="showPasswords ? 'Hide passwords' : 'Show passwords'" @click="showPasswords = !showPasswords">
                <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="2.5" /></svg>
              </button>
            </div>
          </div>

          <div>
            <label for="new-password" class="mb-1 block text-sm font-medium text-slate-700">New password <span class="text-red-600">*</span></label>
            <input
              id="new-password"
              v-model="form.new_password"
              :type="showPasswords ? 'text' : 'password'"
              required
              autocomplete="new-password"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
            <div v-if="form.new_password" class="mt-3">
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
            <label for="confirm-password" class="mb-1 block text-sm font-medium text-slate-700">Confirm new password <span class="text-red-600">*</span></label>
            <input
              id="confirm-password"
              v-model="form.confirm_password"
              :type="showPasswords ? 'text' : 'password'"
              required
              autocomplete="new-password"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <p v-if="errorMessage" class="text-sm text-red-600" role="alert">{{ errorMessage }}</p>
          <p v-if="successMessage" class="text-sm font-medium text-emerald-700" role="status">{{ successMessage }}</p>

          <button
            type="submit"
            :disabled="isSubmitting || !!successMessage"
            class="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300"
          >
            {{ isSubmitting ? 'Saving...' : 'Set new password' }}
          </button>
        </form>

        <button type="button" class="mt-4 text-xs font-semibold text-slate-500 underline-offset-2 hover:text-slate-700 hover:underline" @click="signOut">
          Sign out instead
        </button>
      </div>
    </section>
  </main>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as authApi from '@/services/authApi'
import { useAuthStore } from '@/stores/auth'
import safeAlertLogo from '@/assets/images/safe-alert-logo.png'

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
  const checks = [password.length >= 12, /[a-z]/.test(password), /[A-Z]/.test(password), /\d/.test(password), /[^A-Za-z0-9]/.test(password)]
  const passed = checks.filter(Boolean).length
  const score = passed <= 1 ? 1 : passed <= 2 ? 2 : passed <= 3 ? 3 : 4
  const levels = [
    { label: 'Weak', barClass: 'bg-red-500', textClass: 'text-red-600' },
    { label: 'Fair', barClass: 'bg-amber-500', textClass: 'text-amber-600' },
    { label: 'Good', barClass: 'bg-blue-500', textClass: 'text-blue-600' },
    { label: 'Strong', barClass: 'bg-emerald-500', textClass: 'text-emerald-600' },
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
  router.replace({ name: 'access-select' })
}
</script>
