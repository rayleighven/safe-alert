<template>
  <AuthSplitShell
    :show-background-image="false"
    eyebrow="Sign in"
    headline="Choose your service area."
    description="Select the barangay or municipal department where your SAFE-ALERT account is registered."
  >
    <AppPageHeader
      title="Choose your area"
      description="Select the jurisdiction associated with your account."
    />

    <div class="mt-6 space-y-3" aria-label="Available service areas">
      <AppCard
        v-for="area in areas"
        :key="area.value"
        as="button"
        type="button"
        interactive
        class="group flex w-full items-center justify-between gap-4 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        @click="chooseArea(area.value)"
      >
        <span class="min-w-0">
          <span class="block text-base font-semibold text-ink">{{ area.label }}</span>
          <span class="mt-1 block text-sm leading-relaxed text-ink-muted">{{ area.description }}</span>
        </span>
        <svg class="h-5 w-5 shrink-0 text-ink-faint transition-transform group-hover:translate-x-0.5 group-hover:text-navy" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" />
        </svg>
      </AppCard>
    </div>

    <AppButton :to="{ name: 'landing' }" variant="ghost" class="mt-5">
      <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" d="M10.5 19.5 3 12m0 0 7.5-7.5M3 12h18" />
      </svg>
      Back to welcome
    </AppButton>
  </AuthSplitShell>
</template>

<script setup>
import { useRouter } from 'vue-router'
import AuthSplitShell from '@/components/auth/AuthSplitShell.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'

const router = useRouter()
const areas = [
  { value: 'Cambanac', label: 'Barangay Cambanac', description: 'Registered residents and barangay staff.' },
  { value: 'Poblacion', label: 'Barangay Poblacion', description: 'Registered residents and barangay staff.' },
  { value: 'MDRRMO', label: 'MDRRMO Baclayon', description: 'Municipal disaster risk reduction and management officers.' },
]

function chooseArea(access) {
  router.push({ name: 'login', query: { access } })
}
</script>
