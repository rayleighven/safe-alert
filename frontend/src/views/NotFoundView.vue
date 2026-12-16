<template>
  <AuthCenteredShell>
    <AppCard class="text-center" padding="lg">
      <AppBadge tone="info">Error 404</AppBadge>
      <h1 class="mt-4 text-3xl font-bold tracking-tight text-ink">Page not found</h1>
      <p class="mt-3 text-base leading-relaxed text-ink-muted">That page may have moved or the address may be incorrect.</p>
      <AppButton :to="{ name: 'landing' }" class="mt-7">Return to home</AppButton>
    </AppCard>
  </AuthCenteredShell>
</template>

<script setup>
import AuthCenteredShell from '@/components/auth/AuthCenteredShell.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
</script>
