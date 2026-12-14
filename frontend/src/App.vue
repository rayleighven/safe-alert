<template>
  <router-view v-if="!route.meta.requiresAuth" />
  <ResidentShell v-else-if="isResident">
    <router-view />
  </ResidentShell>
  <AppShell v-else>
    <router-view />
  </AppShell>
  <ConfirmHost />
</template>
 
<script setup>
import { useRoute } from 'vue-router'
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useSessionIdle } from '@/composables/useSessionIdle'
import AppShell from '@/components/dashboard/AppShell.vue'
import ConfirmHost from '@/components/ConfirmHost.vue'
import ResidentShell from '@/components/dashboard/ResidentShell.vue'

const route = useRoute()
const authStore = useAuthStore()
const isResident = computed(() => authStore.user?.role === 'Resident')

// Enforces the 15-minute inactivity logout (matching ACCESS_TOKEN_LIFETIME)
// independently of silent token refreshes. Manual logout remains unchanged.
useSessionIdle()
</script>
