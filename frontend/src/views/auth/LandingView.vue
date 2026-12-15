<template>
  <div ref="landingRoot" class="landing-page min-h-screen overflow-hidden bg-paper text-ink">
    <a
      href="#main"
      class="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-3 focus:text-sm focus:font-semibold focus:text-ink focus:shadow-[var(--sa-shadow-2)]"
    >
      Skip to content
    </a>

    <header class="relative z-10 border-b border-line bg-paper">
      <div class="mx-auto flex w-full max-w-7xl items-center gap-4 px-5 py-3 sm:px-8">
        <router-link to="/" class="flex min-h-11 items-center gap-3 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]">
          <img :src="safeAlertLogo" alt="SAFE-ALERT logo" class="h-10 w-10 object-contain" />
          <span class="leading-tight">
            <span class="block text-base font-bold tracking-tight text-ink">SAFE-ALERT</span>
            <span class="block text-xs font-medium text-ink-faint">Baclayon, Bohol</span>
          </span>
        </router-link>

        <nav class="ml-auto hidden items-center gap-7 text-sm font-semibold text-ink-secondary md:flex" aria-label="Page sections">
          <a href="#resources" class="rounded-sm transition-colors hover:text-navy focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[color:var(--sa-focus)]">Resources</a>
          <a href="#getting-started" class="rounded-sm transition-colors hover:text-navy focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[color:var(--sa-focus)]">Getting started</a>
          <a href="#community" class="rounded-sm transition-colors hover:text-navy focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[color:var(--sa-focus)]">Community</a>
        </nav>

        <router-link
          :to="authStore.isAuthenticated ? { name: 'dashboard' } : { name: 'access-select' }"
          class="ml-auto inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-navy px-5 text-sm font-semibold text-white transition-[transform,background-color,box-shadow] duration-150 hover:-translate-y-0.5 hover:bg-navy-strong hover:shadow-card active:translate-y-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)] md:ml-0"
        >
          {{ authStore.isAuthenticated ? 'Dashboard' : 'Sign in' }}
        </router-link>
      </div>
    </header>

    <main id="main">
      <section class="relative bg-paper">
        <div class="pointer-events-none absolute -right-20 -top-24 h-80 w-80 rounded-full border border-line sm:-right-12 sm:top-0" aria-hidden="true" />
        <div class="pointer-events-none absolute -right-8 -top-12 h-56 w-56 rounded-full border border-line" aria-hidden="true" />

        <div class="relative mx-auto grid w-full max-w-7xl items-center gap-10 px-5 py-12 sm:px-8 sm:py-16 lg:grid-cols-[0.92fr_1.08fr] lg:gap-14 lg:py-20">
          <div class="hero-copy hero-in hero-in-1 max-w-2xl">
            <p class="flex items-center gap-3 text-xs font-bold uppercase tracking-[0.16em] text-ochre-strong">
              <span class="h-px w-8 bg-ochre" aria-hidden="true" />
              Community readiness · Baclayon
            </p>

            <h1 class="mt-6 max-w-xl text-[2.75rem] font-semibold leading-[1.04] tracking-[-0.045em] text-ink sm:text-[3.75rem]">
              Know where to turn. <span class="text-navy">Know what to do.</span>
            </h1>

            <p class="mt-6 max-w-lg text-base leading-relaxed text-ink-secondary sm:text-lg">
              SAFE-ALERT brings community advisories, evacuation information, hazard maps, and household readiness together for residents and local response teams.
            </p>

            <div class="mt-8 flex flex-wrap items-center gap-3">
              <router-link
                :to="authStore.isAuthenticated ? { name: 'dashboard' } : { name: 'access-select' }"
                class="inline-flex min-h-12 items-center justify-center gap-3 rounded-md bg-ochre px-6 text-base font-semibold text-white transition-[transform,background-color,box-shadow] duration-150 hover:-translate-y-0.5 hover:bg-ochre-strong hover:shadow-card active:translate-y-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              >
                {{ authStore.isAuthenticated ? 'Open dashboard' : 'Sign in to SAFE-ALERT' }}
                <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14m-6-6 6 6-6 6" />
                </svg>
              </router-link>
              <a
                href="#resources"
                class="inline-flex min-h-12 items-center justify-center rounded-md border border-line-strong px-5 text-base font-semibold text-navy transition-[transform,background-color,border-color] duration-150 hover:-translate-y-0.5 hover:border-navy hover:bg-navy-soft active:translate-y-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              >
                Explore resources
              </a>
            </div>

            <p class="mt-5 max-w-lg text-sm leading-relaxed text-ink-muted">
              Accounts are provided by your Barangay Secretary. SAFE-ALERT does not offer self-registration.
            </p>
          </div>

          <figure class="hero-illustration hero-in hero-in-2 relative mx-auto w-full max-w-[650px] lg:ml-auto">
            <svg
              viewBox="0 0 640 500"
              class="readiness-map block h-auto w-full"
              role="img"
              aria-labelledby="readiness-map-title readiness-map-description"
            >
              <title id="readiness-map-title">A connected community</title>
              <desc id="readiness-map-description">An illustration links household readiness, local advisories, and evacuation centers along a shared community route.</desc>
              <defs>
                <pattern id="map-dots" width="24" height="24" patternUnits="userSpaceOnUse">
                  <circle cx="1" cy="1" r="1" fill="var(--sa-ink-inverse)" opacity="0.2" />
                </pattern>
              </defs>

              <rect x="12" y="10" width="616" height="476" rx="18" fill="var(--sa-navy-strong)" />
              <rect x="12" y="10" width="616" height="476" rx="18" fill="url(#map-dots)" />

              <!-- Topographic contour lines give the graphic a local map character without representing live map data. -->
              <g fill="none" stroke="var(--sa-ink-inverse)" stroke-width="1.3" opacity="0.12">
                <path d="M-10 93c70-44 108-42 158-7s97 34 145 2 106-42 164-9 102 35 197-19" />
                <path d="M-10 112c68-40 107-39 155-5s94 32 143 1 105-39 161-7 101 33 199-18" />
                <path d="M-10 131c66-37 106-36 152-3s91 29 140 0 103-36 158-5 100 31 202-17" />
                <path d="M-8 368c61-30 112-24 155 4s90 34 146 8 113-35 165-4 96 40 193 5" />
                <path d="M-8 388c59-27 109-21 152 6s87 31 143 7 111-32 162-2 94 37 202 5" />
                <path d="M-8 408c57-24 106-19 149 7s84 28 140 6 109-29 159 0 92 34 211 5" />
                <path d="M416 13c-27 38-25 62 3 89s39 59 15 93-26 61 4 92 34 61 5 101" />
                <path d="M437 13c-24 37-21 60 6 86s36 57 13 90-23 59 6 89 31 59 4 98" />
                <path d="M458 13c-21 35-18 57 9 83s33 54 11 86-20 56 7 85 28 57 3 95" />
              </g>

              <!-- Roads -->
              <g fill="none" stroke-linecap="round" stroke-linejoin="round">
                <path d="M66 305c72 6 98-60 174-59 68 1 73 73 143 69 61-4 73-87 139-84 34 2 45 18 58 32" stroke="var(--sa-ink-inverse)" stroke-width="31" opacity="0.11" />
                <path d="M66 305c72 6 98-60 174-59 68 1 73 73 143 69 61-4 73-87 139-84 34 2 45 18 58 32" stroke="var(--sa-ink-inverse)" stroke-width="1.5" opacity="0.35" stroke-dasharray="6 8" />
                <path d="M217 246c4-66 83-67 105-118 15-34 0-57-14-76" stroke="var(--sa-ink-inverse)" stroke-width="22" opacity="0.08" />
                <path d="M217 246c4-66 83-67 105-118 15-34 0-57-14-76" stroke="var(--sa-ink-inverse)" stroke-width="1.3" opacity="0.3" stroke-dasharray="5 8" />
                <path d="M383 315c18 67 87 65 116 117" stroke="var(--sa-ink-inverse)" stroke-width="20" opacity="0.08" />
                <path d="M383 315c18 67 87 65 116 117" stroke="var(--sa-ink-inverse)" stroke-width="1.3" opacity="0.3" stroke-dasharray="5 8" />
              </g>

              <!-- Shared response route -->
              <path class="readiness-route" d="M128 291c47 1 65-45 111-45 57 0 76 55 131 55 56 0 76-75 136-75" pathLength="1" fill="none" stroke="var(--sa-ochre-line)" stroke-width="3" stroke-linecap="round" />

              <!-- Household node -->
              <g transform="translate(67 246)">
                <circle cx="60" cy="59" r="43" fill="var(--sa-navy)" stroke="var(--sa-ink-inverse)" stroke-opacity="0.25" />
                <path d="m43 61 17-15 17 15v18H48V61Zm11 18V66h12v13" fill="none" stroke="var(--sa-ink-inverse)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
                <circle cx="60" cy="59" r="51" fill="none" stroke="var(--sa-ochre-line)" stroke-width="1.5" opacity="0.55" />
              </g>

              <!-- Advisory node -->
              <g transform="translate(264 32)">
                <circle cx="44" cy="44" r="34" fill="var(--sa-ochre)" />
                <path d="M44 23v27m0 12h.02" fill="none" stroke="white" stroke-width="4" stroke-linecap="round" />
                <circle cx="44" cy="44" r="42" fill="none" stroke="var(--sa-ochre-line)" stroke-width="1.5" opacity="0.7" />
              </g>

              <!-- Evacuation center node -->
              <g transform="translate(423 214)">
                <circle cx="48" cy="48" r="38" fill="var(--sa-ink-inverse)" />
                <path d="M28 43 48 28l20 15v26H28V43Zm14 26V52h12v17M37 46h.1m10.9 0h.1m10.9 0h.1" fill="none" stroke="var(--sa-navy)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
                <circle cx="48" cy="48" r="46" fill="none" stroke="var(--sa-ink-inverse)" stroke-width="1.2" opacity="0.55" />
              </g>

              <!-- Labels -->
              <g font-family="var(--sa-font-sans)" font-size="12" font-weight="700" letter-spacing="1.1">
                <rect x="252" y="129" width="128" height="29" rx="4" fill="var(--sa-navy)" stroke="var(--sa-line-inverse)" />
                <text x="266" y="148" fill="var(--sa-ink-inverse)">LOCAL ADVISORIES</text>
                <rect x="47" y="355" width="137" height="29" rx="4" fill="var(--sa-navy)" stroke="var(--sa-line-inverse)" />
                <text x="61" y="374" fill="var(--sa-ink-inverse)">HOUSEHOLDS</text>
                <rect x="390" y="313" width="181" height="29" rx="4" fill="var(--sa-navy)" stroke="var(--sa-line-inverse)" />
                <text x="404" y="332" fill="var(--sa-ink-inverse)">EVACUATION CENTERS</text>
              </g>

              <g transform="translate(514 48)">
                <circle cx="36" cy="36" r="29" fill="var(--sa-navy)" stroke="var(--sa-line-inverse)" />
                <path d="M36 18v36M18 36h36M23 23l26 26m0-26L23 49" stroke="var(--sa-ochre-line)" stroke-width="1.5" stroke-linecap="round" opacity="0.85" />
                <circle cx="36" cy="36" r="4" fill="var(--sa-ochre-line)" />
              </g>
              <text x="42" y="456" fill="var(--sa-ink-inverse-muted)" font-family="var(--sa-font-sans)" font-size="11" font-weight="600" letter-spacing="1.4">ONE COMMUNITY · SHARED READINESS</text>
            </svg>
            <figcaption class="mt-3 flex items-center gap-2 pl-1 text-xs font-medium uppercase tracking-[0.12em] text-ink-faint">
              <span class="h-2 w-2 rounded-full bg-ochre" aria-hidden="true" />
              A shared view of local readiness
            </figcaption>
          </figure>
        </div>
      </section>

      <section id="resources" class="border-y border-line bg-surface">
        <div class="mx-auto w-full max-w-7xl px-5 py-14 sm:px-8 sm:py-16">
          <div class="grid gap-8 md:grid-cols-[0.72fr_1.28fr] md:gap-14">
            <div>
              <p class="text-xs font-bold uppercase tracking-[0.16em] text-ochre-strong">Local resources</p>
              <h2 class="mt-3 max-w-sm text-3xl font-semibold leading-tight tracking-tight text-ink">A clearer picture for every response.</h2>
            </div>
            <div>
              <p class="max-w-2xl text-base leading-relaxed text-ink-muted">
                From household information to community-level updates, SAFE-ALERT helps residents and response teams find the details they need in one place.
              </p>
              <div class="mt-7 grid gap-x-8 sm:grid-cols-2">
                <article v-for="(feature, index) in features" :key="feature.title" class="reveal-on-scroll grid grid-cols-[2.75rem_1fr] gap-3 border-t border-line py-5" :style="{ '--reveal-delay': `${index * 70}ms` }">
                  <span class="pt-0.5 text-sm font-semibold tabular-nums text-ochre">0{{ index + 1 }}</span>
                  <div>
                    <div class="flex items-center gap-2">
                      <svg class="h-5 w-5 shrink-0 text-navy" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                        <path stroke-linecap="round" stroke-linejoin="round" :d="feature.icon" />
                      </svg>
                      <h3 class="text-base font-semibold text-ink">{{ feature.title }}</h3>
                    </div>
                    <p class="mt-2 text-sm leading-relaxed text-ink-muted">{{ feature.detail }}</p>
                  </div>
                </article>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="getting-started" class="bg-paper">
        <div class="mx-auto w-full max-w-7xl px-5 py-14 sm:px-8 sm:py-16">
          <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p class="text-xs font-bold uppercase tracking-[0.16em] text-ochre-strong">Getting started</p>
              <h2 class="mt-3 text-3xl font-semibold leading-tight tracking-tight text-ink">Three steps to get connected.</h2>
            </div>
            <p class="max-w-md text-base leading-relaxed text-ink-muted">Your local office can help you access the information for your household and barangay.</p>
          </div>

          <ol class="mt-9 grid gap-0 border-y border-line md:grid-cols-3">
            <li v-for="(step, index) in steps" :key="step.title" class="reveal-on-scroll relative border-b border-line py-6 last:border-b-0 md:border-b-0 md:border-r md:px-6 md:first:pl-0 md:last:border-r-0" :style="{ '--reveal-delay': `${index * 90}ms` }">
              <span class="text-sm font-bold tabular-nums text-ochre">STEP 0{{ index + 1 }}</span>
              <h3 class="mt-3 text-lg font-semibold tracking-tight text-ink">{{ step.title }}</h3>
              <p class="mt-2 max-w-sm text-base leading-relaxed text-ink-muted">{{ step.detail }}</p>
            </li>
          </ol>
        </div>
      </section>

      <section id="community" class="border-t border-line bg-navy text-white">
        <div class="mx-auto grid w-full max-w-7xl gap-9 px-5 py-12 sm:px-8 sm:py-14 lg:grid-cols-[1fr_0.8fr] lg:items-center">
          <div>
            <p class="text-xs font-bold uppercase tracking-[0.16em] text-ochre-line">For the community</p>
            <h2 class="mt-3 max-w-2xl text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">Local information. Shared responsibility.</h2>
          </div>
          <ul class="grid gap-4 sm:grid-cols-3 lg:grid-cols-1">
            <li v-for="(audience, index) in audiences" :key="audience.title" class="reveal-on-scroll border-l border-white/25 pl-4" :style="{ '--reveal-delay': `${index * 80}ms` }">
              <h3 class="font-semibold text-white">{{ audience.title }}</h3>
              <p class="mt-1 text-sm leading-relaxed text-ink-inverse-muted">{{ audience.detail }}</p>
            </li>
          </ul>
        </div>
      </section>

      <section class="bg-ochre-soft">
        <div class="mx-auto flex w-full max-w-7xl flex-col gap-5 px-5 py-10 sm:px-8 md:flex-row md:items-center md:justify-between">
          <div class="max-w-2xl">
            <p class="text-xs font-bold uppercase tracking-[0.16em] text-ochre-strong">Need an account?</p>
            <h2 class="mt-2 text-2xl font-semibold leading-tight tracking-tight text-ink">Contact your Barangay Secretary.</h2>
            <p class="mt-2 text-base leading-relaxed text-ink-secondary">Accounts are issued by the barangay. Contact your secretary if you need a new account or password reset.</p>
          </div>
          <router-link
            :to="authStore.isAuthenticated ? { name: 'dashboard' } : { name: 'access-select' }"
            class="inline-flex min-h-12 shrink-0 items-center justify-center gap-3 rounded-md bg-navy px-6 text-base font-semibold text-white transition-[transform,background-color,box-shadow] duration-150 hover:-translate-y-0.5 hover:bg-navy-strong hover:shadow-card active:translate-y-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          >
            {{ authStore.isAuthenticated ? 'Go to dashboard' : 'Go to sign in' }}
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14m-6-6 6 6-6 6" />
            </svg>
          </router-link>
        </div>
      </section>
    </main>

    <footer class="border-t border-line bg-paper">
      <div class="mx-auto flex w-full max-w-7xl flex-col gap-4 px-5 py-7 sm:px-8 md:flex-row md:items-center md:justify-between">
        <div class="flex items-center gap-3">
          <img :src="safeAlertLogo" alt="" class="h-9 w-9 object-contain" />
          <p class="text-sm text-ink-muted">
            <span class="font-semibold text-ink">SAFE-ALERT</span> · Municipality of Baclayon, Bohol
          </p>
        </div>
        <p class="max-w-xl text-xs leading-relaxed text-ink-faint">
          Household vulnerability records are safeguarded under Republic Act 10173 (Data Privacy Act of 2012).
        </p>
        <p class="text-xs text-ink-faint">&copy; {{ new Date().getFullYear() }} SAFE-ALERT</p>
      </div>
    </footer>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import safeAlertLogo from '@/assets/images/safe-alert-logo.png'
import { useAuthStore } from '@/stores/auth'

const landingRoot = ref(null)
const authStore = useAuthStore()
let revealObserver

onMounted(() => {
  if (!('IntersectionObserver' in window) || !landingRoot.value) return

  const revealItems = landingRoot.value.querySelectorAll('.reveal-on-scroll')
  if (!revealItems.length) return

  landingRoot.value.classList.add('motion-ready')
  revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible')
        observer.unobserve(entry.target)
      }
    })
  }, { threshold: 0.12, rootMargin: '0px 0px -36px 0px' })

  revealItems.forEach((item) => revealObserver.observe(item))
})

onBeforeUnmount(() => revealObserver?.disconnect())

const features = [
  {
    title: 'Emergency advisories',
    detail: 'Barangay announcements and warnings in one feed, with emergency updates surfaced first.',
    icon: 'M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z',
  },
  {
    title: 'Evacuation centers',
    detail: 'Review reported capacity and occupancy to see where space may be available.',
    icon: 'M4 20h16M6 20V8l6-4 6 4v12m-9-8h.01M12 12h.01m3 0h.01m-6 4h.01m3 0h.01m3 0h.01',
  },
  {
    title: 'Household readiness',
    detail: 'Household records and vulnerability flags help responders identify who may need support first.',
    icon: 'M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75',
  },
  {
    title: 'Hazard maps',
    detail: 'Flood, storm surge, and landslide references for the barangay, including Project NOAH layers.',
    icon: 'm9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15',
  },
]

const steps = [
  {
    title: 'Get your account',
    detail: 'Your Barangay Secretary issues a username and a temporary password for your household.',
  },
  {
    title: 'Sign in to your area',
    detail: 'Choose your barangay or the municipal office, then sign in with the credentials you were given.',
  },
  {
    title: 'Stay informed',
    detail: 'Review your household, follow advisories, and check evacuation centers before you need them.',
  },
]

const audiences = [
  {
    title: 'Residents',
    detail: 'Household details, advisories, and evacuation center information.',
  },
  {
    title: 'Barangay officials',
    detail: 'Household records, vulnerability flags, and check-in tracking.',
  },
  {
    title: 'MDRRMO Baclayon',
    detail: 'Municipal-level readiness across Cambanac and Poblacion.',
  },
]
</script>

<style scoped>
.hero-in {
  animation: rise-in 650ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
}

.hero-in-1 {
  animation-delay: 60ms;
}

.hero-in-2 {
  animation-delay: 170ms;
}

.readiness-route {
  stroke-dasharray: 1;
  stroke-dashoffset: 1;
  animation: trace-route 1300ms cubic-bezier(0.2, 0.8, 0.2, 1) 380ms forwards;
}

.landing-page.motion-ready .reveal-on-scroll {
  opacity: 0;
  transform: translateY(16px);
  transition: opacity 480ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 480ms cubic-bezier(0.2, 0.8, 0.2, 1);
  transition-delay: var(--reveal-delay, 0ms);
}

.landing-page.motion-ready .reveal-on-scroll.is-visible {
  opacity: 1;
  transform: translateY(0);
}

@keyframes rise-in {
  from {
    opacity: 0;
    transform: translateY(18px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes trace-route {
  to {
    stroke-dashoffset: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero-in {
    animation: none;
  }

  .readiness-route {
    animation: none;
    stroke-dashoffset: 0;
  }

  .landing-page.motion-ready .reveal-on-scroll,
  .landing-page.motion-ready .reveal-on-scroll.is-visible {
    opacity: 1;
    transform: none;
    transition: none;
  }
}
</style>
