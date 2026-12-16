<template>
  <main class="area-shell min-h-screen bg-slate-50 lg:grid lg:grid-cols-2">
    <!-- Left Hero Column with Bohol Church Background -->
    <section
      class="relative hidden overflow-hidden bg-cover bg-center px-12 py-14 text-white lg:flex lg:flex-col lg:justify-between"
      :style="{ backgroundImage: `url(${churchBackground})` }"
    >
      <div class="absolute inset-0 bg-gradient-to-br from-[#071b33]/95 via-[#0d2f57]/90 to-[#1e40af]/80" />

      <div class="relative flex items-center gap-3.5">
        <img :src="safeAlertLogo" alt="SAFE-ALERT logo" class="h-12 w-12 object-contain drop-shadow" />
        <div>
          <p class="text-lg font-extrabold tracking-wide text-white">SAFE-ALERT</p>
          <p class="text-xs font-medium text-blue-200/90">Barangay Disaster Readiness System</p>
        </div>
      </div>

      <div class="relative max-w-xl">
        <p class="mb-3 text-xs font-bold uppercase tracking-[0.2em] text-blue-300">Authentication Portal</p>
        <h1 class="text-4xl font-extrabold leading-tight tracking-tight xl:text-5xl text-white">
          Choose your service area.
        </h1>
        <p class="mt-5 max-w-lg text-sm sm:text-base leading-relaxed text-blue-100/90">
          Select the barangay or municipal department where your authorized SAFE-ALERT account is registered.
        </p>
      </div>

      <p class="relative text-xs text-blue-200/80 border-t border-white/10 pt-4">
        Baclayon, Bohol &middot; Disaster Risk Reduction and Management
      </p>
    </section>

    <!-- Right Column: Area Selection List -->
    <section class="area-panel-section flex min-h-screen items-center justify-center px-6 py-12 sm:px-10 lg:px-14">
      <div class="area-panel w-full max-w-md">
        <div class="area-intro text-center">
          <router-link to="/" class="area-brand inline-flex items-center gap-2">
            <img :src="safeAlertLogo" alt="SAFE-ALERT logo" class="area-brand-logo h-10 w-10 object-contain drop-shadow" />
            <span class="area-brand-name text-lg font-extrabold tracking-tight text-slate-800">
              SAFE-<span class="text-blue-600">ALERT</span>
            </span>
          </router-link>
          <h2 class="area-title mt-5 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Choose your area</h2>
          <p class="area-description mt-2 text-xs text-slate-500 sm:text-sm">
            Select the designated community jurisdiction for your login.
          </p>
        </div>

        <div class="area-list mt-8 flex flex-col gap-3">
          <button
            v-for="area in areas"
            :key="area.value"
            type="button"
            class="area-card group w-full rounded-2xl border border-slate-200/80 bg-white p-4 text-left shadow-card transition-all duration-200 hover:border-blue-400 hover:bg-blue-50/50 hover:shadow-card-hover"
            @click="chooseArea(area.value)"
          >
            <div class="area-card-row flex items-center justify-between gap-3">
              <div class="area-card-copy min-w-0 flex-1">
                <p class="area-card-title text-sm font-bold text-slate-900 transition-colors group-hover:text-blue-900">{{ area.label }}</p>
                <p class="area-card-description mt-0.5 text-xs text-slate-500">{{ area.description }}</p>
              </div>
              <svg class="area-card-arrow h-5 w-5 shrink-0 text-slate-400 transition-transform group-hover:translate-x-1 group-hover:text-blue-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" />
              </svg>
            </div>
          </button>
        </div>

        <router-link
          :to="{ name: 'landing' }"
          class="area-back mt-6 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 transition-colors hover:text-blue-600"
        >
          <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M10.5 19.5 3 12m0 0 7.5-7.5M3 12h18" />
          </svg>
          <span>Back to welcome</span>
        </router-link>
      </div>
    </section>
  </main>
</template>

<script setup>
import { useRouter } from 'vue-router'
import churchBackground from '@/assets/images/baclayonchurch.jpg'
import safeAlertLogo from '@/assets/images/safe-alert-logo.png'

const router = useRouter()
const areas = [
  { value: 'Cambanac', label: 'Barangay Cambanac', description: 'For registered residents and Barangay Cambanac staff.' },
  { value: 'Poblacion', label: 'Barangay Poblacion', description: 'For registered residents and Barangay Poblacion staff.' },
  { value: 'MDRRMO', label: 'MDRRMO Baclayon', description: 'For municipal disaster risk reduction and management officers.' },
]

function chooseArea(access) {
  router.push({ name: 'login', query: { access } })
}
</script>

<style scoped>
/*
 * Phone-sized viewports: keep the selection list near the top of the screen
 * instead of floating it in the middle of a full-height column, and tighten
 * the spacing between the brand, heading, copy, cards, and back link.
 */
@media (max-width: 767.98px), (orientation: landscape) and (max-height: 480px) {
  .area-shell {
    min-height: 100dvh;
  }

  .area-panel-section {
    min-height: 100dvh;
    align-items: flex-start;
    padding-top: max(1rem, env(safe-area-inset-top, 0px));
    padding-right: max(1rem, env(safe-area-inset-right, 0px));
    padding-bottom: max(1.5rem, env(safe-area-inset-bottom, 0px));
    padding-left: max(1rem, env(safe-area-inset-left, 0px));
  }

  .area-panel {
    max-width: 30rem;
  }

  .area-brand {
    min-height: 2.75rem;
    padding-inline: 0.25rem;
  }

  .area-brand-logo {
    width: 2.25rem;
    height: 2.25rem;
  }

  .area-brand-name {
    font-size: 1.0625rem;
  }

  .area-title {
    margin-top: 0.625rem;
    font-size: 1.5rem;
    line-height: 1.2;
  }

  .area-description {
    margin-top: 0.3125rem;
    font-size: 0.8125rem;
    line-height: 1.45;
  }

  .area-list {
    margin-top: 1rem;
    gap: 0.625rem;
  }

  .area-card {
    padding: 0.625rem 0.75rem;
    border-radius: 0.875rem;
  }

  .area-card-row {
    gap: 0.75rem;
  }

  .area-card-title {
    font-size: 0.875rem;
    line-height: 1.25;
    overflow-wrap: anywhere;
  }

  .area-card-description {
    margin-top: 0.0625rem;
    font-size: 0.75rem;
    line-height: 1.35;
    overflow-wrap: anywhere;
  }

  .area-card-arrow {
    width: 1rem;
    height: 1rem;
  }

  .area-back {
    margin-top: 0.75rem;
    min-height: 2.75rem;
    padding-inline: 0.125rem;
    font-size: 0.8125rem;
  }
}

@media (orientation: landscape) and (max-height: 480px) {
  .area-panel-section {
    padding-top: max(0.75rem, env(safe-area-inset-top, 0px));
    padding-bottom: max(0.75rem, env(safe-area-inset-bottom, 0px));
  }
}

@media (orientation: landscape) and (max-height: 420px) {
  .area-panel-section {
    padding-top: max(0.5rem, env(safe-area-inset-top, 0px));
    padding-bottom: max(0.5rem, env(safe-area-inset-bottom, 0px));
  }

  .area-list {
    gap: 0.5rem;
  }

  .area-back {
    margin-top: 0.5rem;
  }
}
</style>
