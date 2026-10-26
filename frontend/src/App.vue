<template>
  <router-view v-if="!route.meta.requiresAuth" />
  <ResidentShell v-else-if="isResident">
    <router-view />
  </ResidentShell>
  <AppShell v-else>
    <router-view />
  </AppShell>
</template>
 
<script setup>
import { useRoute } from 'vue-router'
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import AppShell from '@/components/dashboard/AppShell.vue'
import ResidentShell from '@/components/dashboard/ResidentShell.vue'

const route = useRoute()
const authStore = useAuthStore()
const isResident = computed(() => authStore.user?.role === 'Resident')
</script>
