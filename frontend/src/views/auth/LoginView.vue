<template>
  <AuthSplitShell
    :show-background-image="false"
    eyebrow="Authorized access"
    headline="Be informed. Be prepared. Stay safe."
    description="Coordinate household preparedness, evacuation information, and emergency advisories in Baclayon, Bohol."
  >
    <div class="mb-6">
      <h2 class="text-2xl font-bold tracking-tight text-ink sm:text-3xl">Sign in</h2>
      <div class="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-4 py-3 shadow-card">
        <div class="flex min-w-0 items-center gap-3">
          <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-navy-soft text-navy" aria-hidden="true">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M15 10.5a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
              <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1 1 15 0Z" />
            </svg>
          </span>
          <div class="min-w-0">
            <p class="text-sm text-ink-muted">{{ accessLabel ? 'Signing in for' : 'Access area' }}</p>
            <p class="truncate text-base font-semibold text-ink">{{ accessLabel || 'Authorized community' }}</p>
          </div>
        </div>
        <AppButton :to="{ name: 'access-select' }" variant="secondary" size="sm" class="shrink-0">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M7.5 21 3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" />
          </svg>
          {{ accessLabel ? 'Change area' : 'Choose area' }}
        </AppButton>
      </div>
    </div>

    <AppCard as="form" padding="lg" data-skip-required-validation="true" @submit.prevent="handleLogin">
      <div class="space-y-4">
        <div>
          <AppInput
            ref="usernameInputRef"
            v-model.trim="username"
            field-id="login-username"
            name="username"
            label="Username"
            autocomplete="username"
            placeholder="Enter your username"
            required
          />
          <div v-if="isRememberedPrefill" class="mt-1.5 flex justify-end">
            <button
              type="button"
              class="text-xs font-medium text-navy underline-offset-2 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              @click="useDifferentAccount"
            >
              Not you? Use a different account
            </button>
          </div>
        </div>

        <AppInput
          ref="passwordInputRef"
          v-model="password"
          field-id="login-password"
          name="password"
          :type="showPassword ? 'text' : 'password'"
          label="Password"
          autocomplete="current-password"
          placeholder="Enter your password"
          required
        >
          <template #suffix>
            <button
              type="button"
              class="flex h-11 w-11 items-center justify-center rounded-md text-ink-muted hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              :aria-label="showPassword ? 'Hide password' : 'Show password'"
              @click="showPassword = !showPassword"
            >
              <svg v-if="showPassword" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="m3 3 18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 4.2A10.8 10.8 0 0 1 12 4c5 0 8.3 4.1 9.5 6-0.5.8-1.3 2-2.4 3.1M6.2 6.2C4.7 7.4 3.6 9 2.5 10c1.2 1.9 4.5 6 9.5 6 1.1 0 2.1-.2 3-.5" />
              </svg>
              <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M2.5 12S5.8 6 12 6s9.5 6 9.5 6-3.3 6-9.5 6S2.5 12 2.5 12Z" />
                <circle cx="12" cy="12" r="2.5" />
              </svg>
            </button>
          </template>
        </AppInput>

        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <label for="login-remember-me" class="flex min-h-6 cursor-pointer items-center gap-2 text-sm font-medium text-ink">
              <input
                id="login-remember-me"
                v-model="rememberMe"
                type="checkbox"
                class="h-4 w-4 rounded border-line accent-navy focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              />
              <span>Remember me</span>
            </label>
            <p class="mt-1 pl-6 text-xs leading-relaxed text-ink-muted">
              Remember my username and barangay on this device. Don't use on shared computers.
            </p>
          </div>
          <AppButton type="button" variant="ghost" size="sm" class="shrink-0" @click="openPasswordRecovery">Forgot your password?</AppButton>
        </div>

        <AppAlert v-if="isLockedOut" tone="danger">
          Too many invalid login attempts. Try again in {{ formattedRemainingTime }}.
        </AppAlert>
        <AppAlert v-else-if="loginSuccessMessage" tone="ok" role="status">{{ loginSuccessMessage }}</AppAlert>
        <AppAlert v-else-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

        <AppButton type="submit" block :disabled="isLockedOut" :loading="isLoading">
          {{ isLoading ? 'Signing in...' : isLockedOut ? `Locked (${formattedRemainingTime})` : 'Sign in' }}
        </AppButton>
      </div>
    </AppCard>

    <div class="mt-6 border-t border-line pt-5 text-sm leading-relaxed text-ink-muted">
      <p>Need an account? Contact your Barangay Secretary.</p>
      <p class="mt-3 text-sm">Household records are protected under Republic Act 10173 (Data Privacy Act of 2012).</p>
    </div>

    <AppModal
      v-if="recoveryOpen"
      :title="recoveryStep === 'request' ? 'Reset your password' : 'Enter your reset code'"
      description="Recover access to your SAFE-ALERT account."
      size="md"
      @close="closePasswordRecovery"
    >
      <form v-if="recoveryStep === 'request'" id="recovery-request-form" class="space-y-4" @submit.prevent="requestRecoveryCode">
        <p class="text-base leading-relaxed text-ink-secondary">Enter the email address registered to your account. We will email you a six-digit reset code.</p>
        <AppInput v-model.trim="recoveryEmail" field-id="recovery-email" type="email" label="Email address" autocomplete="email" required />
        <AppAlert v-if="recoveryError" tone="danger">{{ recoveryError }}</AppAlert>
        <AppAlert v-if="recoveryMessage" tone="ok" role="status">{{ recoveryMessage }}</AppAlert>
      </form>

      <form v-else id="recovery-confirm-form" class="space-y-4" @submit.prevent="confirmRecoveryCode">
        <p class="text-base leading-relaxed text-ink-secondary">Enter the six-digit code sent to <strong class="break-all text-ink">{{ recoveryEmail }}</strong>, then choose a new password.</p>
        <AppInput v-model.trim="recoveryOtp" field-id="recovery-otp" label="Reset code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code" required />
        <AppInput v-model="recoveryPassword" field-id="recovery-password" type="password" label="New password" autocomplete="new-password" required />
        <AppInput v-model="recoveryPasswordConfirm" field-id="recovery-confirm" type="password" label="Confirm new password" autocomplete="new-password" required />
        <AppAlert v-if="recoveryError" tone="danger">{{ recoveryError }}</AppAlert>
      </form>
      <template #footer>
        <template v-if="recoveryStep === 'request'">
          <AppButton type="button" variant="secondary" @click="closePasswordRecovery">Cancel</AppButton>
          <AppButton type="submit" form="recovery-request-form" :loading="recoveryLoading">{{ recoveryLoading ? 'Sending...' : 'Send code' }}</AppButton>
        </template>
        <template v-else>
          <AppButton type="button" variant="ghost" @click="recoveryStep = 'request'">Resend code</AppButton>
          <AppButton type="submit" form="recovery-confirm-form" :loading="recoveryLoading">{{ recoveryLoading ? 'Resetting...' : 'Reset password' }}</AppButton>
        </template>
      </template>
    </AppModal>
  </AuthSplitShell>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as authApi from '@/services/authApi'
import {
  clearRememberedSignIn,
  isRememberedAreaMatch,
  readRememberedSignIn,
  saveRememberedSignIn,
} from '@/services/rememberedSignIn'
import AuthSplitShell from '@/components/auth/AuthSplitShell.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppModal from '@/components/ui/AppModal.vue'

const username = ref('')
const password = ref('')
const showPassword = ref(false)
const rememberMe = ref(false)
const isRememberedPrefill = ref(false)
const usernameInputRef = ref(null)
const passwordInputRef = ref(null)
const errorMessage = ref('')
const loginSuccessMessage = ref('')
const isLoading = ref(false)
const lockoutUntil = ref(null)
const lockedUsername = ref(null)
const remainingSeconds = ref(0)
const recoveryOpen = ref(false)
const recoveryStep = ref('request')
const recoveryEmail = ref('')
const recoveryOtp = ref('')
const recoveryPassword = ref('')
const recoveryPasswordConfirm = ref('')
const recoveryError = ref('')
const recoveryMessage = ref('')
const recoveryLoading = ref(false)

const LOCKOUT_STORAGE_KEY = 'safe_alert_login_lockout'
let countdownTimer = null

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()
const selectedAccess = computed(() => route.query.access || '')
const accessLabel = computed(() => selectedAccess.value === 'MDRRMO' ? 'MDRRMO' : selectedAccess.value ? `Barangay ${selectedAccess.value}` : '')

const isLockedOut = computed(() => (
  remainingSeconds.value > 0
  && username.value.trim() === lockedUsername.value
))

const formattedRemainingTime = computed(() => {
  const minutes = Math.floor(remainingSeconds.value / 60)
  const seconds = String(remainingSeconds.value % 60).padStart(2, '0')
  return `${minutes}:${seconds}`
})

function clearLockout() {
  lockoutUntil.value = null
  lockedUsername.value = null
  remainingSeconds.value = 0
  localStorage.removeItem(LOCKOUT_STORAGE_KEY)
  if (countdownTimer) {
    window.clearInterval(countdownTimer)
    countdownTimer = null
  }
}

function updateCountdown() {
  const seconds = Math.ceil((lockoutUntil.value - Date.now()) / 1000)
  if (seconds <= 0) {
    clearLockout()
    return
  }
  remainingSeconds.value = seconds
}

function startLockout(usernameToLock, durationSeconds = 60) {
  lockoutUntil.value = Date.now() + durationSeconds * 1000
  lockedUsername.value = usernameToLock.trim()
  localStorage.setItem(LOCKOUT_STORAGE_KEY, JSON.stringify({
    username: lockedUsername.value,
    until: lockoutUntil.value,
  }))
  updateCountdown()
  if (!countdownTimer) {
    countdownTimer = window.setInterval(updateCountdown, 1000)
  }
}

function applyRememberedSignIn() {
  const remembered = readRememberedSignIn()
  if (isRememberedAreaMatch(remembered, selectedAccess.value)) {
    username.value = remembered.username
    password.value = ''
    rememberMe.value = true
    isRememberedPrefill.value = true
    nextTick(() => {
      passwordInputRef.value?.focus()
    })
    return
  }

  username.value = ''
  password.value = ''
  rememberMe.value = false
  isRememberedPrefill.value = false
}

function useDifferentAccount() {
  clearRememberedSignIn()
  username.value = ''
  password.value = ''
  rememberMe.value = false
  isRememberedPrefill.value = false
  nextTick(() => {
    usernameInputRef.value?.focus()
  })
}

watch(selectedAccess, () => {
  applyRememberedSignIn()
})

onMounted(() => {
  applyRememberedSignIn()
  try {
    const savedLockout = JSON.parse(localStorage.getItem(LOCKOUT_STORAGE_KEY))
    if (savedLockout?.username && Number.isFinite(savedLockout.until)) {
      lockoutUntil.value = savedLockout.until
      lockedUsername.value = savedLockout.username
      updateCountdown()
      if (remainingSeconds.value > 0) {
        countdownTimer = window.setInterval(updateCountdown, 1000)
      }
    }
  } catch {
    localStorage.removeItem(LOCKOUT_STORAGE_KEY)
  }
})

onBeforeUnmount(() => {
  if (countdownTimer) {
    window.clearInterval(countdownTimer)
  }
})

async function handleLogin() {
  errorMessage.value = ''
  loginSuccessMessage.value = ''
  const cleanUsername = username.value.trim()
  if (!cleanUsername || !password.value) {
    errorMessage.value = 'Enter your username and password.'
    return
  }
  isLoading.value = true
  try {
    await authStore.login(cleanUsername, password.value, selectedAccess.value)
    if (rememberMe.value) {
      saveRememberedSignIn(cleanUsername, selectedAccess.value)
    } else {
      clearRememberedSignIn()
    }
    router.push({ name: authStore.mustChangePassword ? 'force-password-change' : 'dashboard' })
  } catch (error) {
    if (error.response) {
      const status = error.response.status
      const data = error.response.data || {}

      if (status === 403) {
        startLockout(username.value)
      } else if (status === 401) {
        errorMessage.value = 'The username or password is incorrect.'
      } else {
        errorMessage.value = 'The username or password is incorrect.'
      }
    } else {
      errorMessage.value = 'Unable to reach the server. Please try again.'
    }
  } finally {
    isLoading.value = false
  }
}

function openPasswordRecovery() {
  recoveryOpen.value = true
  recoveryStep.value = 'request'
  recoveryEmail.value = ''
  recoveryError.value = ''
  recoveryMessage.value = ''
}

function closePasswordRecovery() {
  recoveryOpen.value = false
  recoveryEmail.value = ''
  recoveryOtp.value = ''
  recoveryPassword.value = ''
  recoveryPasswordConfirm.value = ''
  recoveryError.value = ''
  recoveryMessage.value = ''
}

async function requestRecoveryCode() {
  recoveryLoading.value = true
  recoveryError.value = ''
  try {
    const response = await authApi.requestPasswordReset(recoveryEmail.value)
    recoveryMessage.value = response.data.detail
    recoveryStep.value = 'confirm'
  } catch (error) {
    // The server rejects addresses that have no account, so show its reason
    // (unknown email, inactive account, delivery failure) instead of a generic one.
    const data = error.response?.data
    recoveryError.value = data
      ? Object.values(data).flat().join(' ')
      : 'We could not process that request. Please try again shortly.'
  } finally {
    recoveryLoading.value = false
  }
}

async function confirmRecoveryCode() {
  recoveryLoading.value = true
  recoveryError.value = ''
  try {
    const response = await authApi.confirmPasswordReset(
      recoveryEmail.value, recoveryOtp.value, recoveryPassword.value, recoveryPasswordConfirm.value,
    )
    closePasswordRecovery()
    errorMessage.value = ''
    loginSuccessMessage.value = response.data.detail
    password.value = ''
  } catch (error) {
    const data = error.response?.data
    recoveryError.value = typeof data === 'object' ? Object.values(data).flat().join(' ') : 'The code could not be verified. Try again.'
  } finally {
    recoveryLoading.value = false
  }
}
</script>
