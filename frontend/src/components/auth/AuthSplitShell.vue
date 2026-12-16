<template>
  <main class="min-h-screen bg-paper lg:grid lg:min-h-[100dvh] lg:grid-cols-2">
    <aside
      class="relative hidden min-h-[100dvh] overflow-hidden bg-navy-chrome px-10 py-12 text-ink-inverse lg:flex lg:flex-col lg:justify-between xl:px-14 xl:py-14"
      :class="{ 'bg-cover bg-center': showBackgroundImage }"
      :style="showBackgroundImage ? { backgroundImage: `url(${churchBackground})` } : undefined"
    >
      <div v-if="showBackgroundImage" class="absolute inset-0 bg-gradient-to-br from-navy-strong/95 via-navy-chrome/90 to-navy/80" aria-hidden="true" />
      <div class="relative flex items-center gap-3">
        <img :src="logo" alt="" class="h-11 w-11 shrink-0 object-contain" />
        <div>
          <p class="text-base font-bold tracking-wide text-white">SAFE-ALERT</p>
          <p class="mt-0.5 text-sm text-ink-inverse-muted">Baclayon, Bohol</p>
        </div>
      </div>

      <div class="relative max-w-xl">
        <p class="text-sm font-semibold uppercase tracking-[0.16em] text-ochre-soft">{{ eyebrow }}</p>
        <h1 class="mt-4 text-4xl font-bold leading-tight tracking-tight text-white xl:text-5xl">{{ headline }}</h1>
        <p class="mt-5 max-w-lg text-base leading-relaxed text-ink-inverse-muted">{{ description }}</p>
      </div>

      <p class="relative border-t border-line-inverse pt-4 text-sm text-ink-inverse-faint">
        Baclayon, Bohol · Disaster Risk Reduction and Management
      </p>
    </aside>

    <section class="flex min-h-[100dvh] items-start justify-center px-4 py-6 sm:items-center sm:px-8 sm:py-10 lg:px-10 xl:px-14">
      <div class="w-full max-w-md">
        <router-link
          :to="{ name: 'landing' }"
          class="mb-7 inline-flex min-h-11 items-center gap-2 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)] sm:mb-8"
          aria-label="SAFE-ALERT home"
        >
          <img :src="logo" alt="" class="h-9 w-9 object-contain" />
          <span class="text-base font-bold tracking-tight text-ink">SAFE-ALERT</span>
        </router-link>
        <slot />
      </div>
    </section>
  </main>
</template>

<script setup>
import churchBackground from '@/assets/images/baclayonchurch.jpg'
import logo from '@/assets/images/safe-alert-logo.png'

defineProps({
  showBackgroundImage: { type: Boolean, default: true },
  eyebrow: { type: String, default: 'Community readiness' },
  headline: { type: String, default: 'Be informed. Be prepared. Stay safe.' },
  description: { type: String, default: 'Emergency coordination and community safety information for Baclayon, Bohol.' },
})
</script>
