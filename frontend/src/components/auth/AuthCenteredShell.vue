<template>
  <main class="flex min-h-[100dvh] items-center justify-center bg-paper px-4 py-8 sm:px-6 sm:py-12">
    <section class="w-full max-w-xl">
      <router-link
        :to="{ name: 'landing' }"
        class="mb-5 inline-flex min-h-11 items-center gap-2 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        aria-label="SAFE-ALERT home"
      >
        <img :src="logo" alt="" class="h-9 w-9 object-contain" />
        <span class="text-base font-bold tracking-tight text-ink">SAFE-ALERT</span>
      </router-link>
      <slot />
    </section>
  </main>
</template>

<script setup>
import logo from '@/assets/images/safe-alert-logo.png'
</script>
