<template>
  <section class="relative overflow-hidden rounded-xl border border-line bg-surface shadow-card">
    <!-- Noticeboard rule: the shared motif across every resident card. -->
    <span class="absolute inset-x-0 top-0 h-0.5 bg-ink" aria-hidden="true" />

    <header class="flex items-start justify-between gap-4 px-5 pb-3.5 pt-5 sm:px-6 sm:pt-6">
      <div class="min-w-0">
        <p v-if="kicker" class="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-faint">{{ kicker }}</p>
        <h2 class="mt-1 text-xl font-semibold leading-snug tracking-tight text-ink">{{ title }}</h2>
        <p v-if="description" class="mt-1 text-[15px] leading-relaxed text-ink-muted">{{ description }}</p>
      </div>

      <router-link
        v-if="to"
        :to="to"
        class="mt-0.5 inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-md px-2 text-sm font-semibold text-navy transition-colors hover:bg-navy-soft focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
      >
        {{ actionLabel }}
        <span aria-hidden="true">→</span>
      </router-link>
      <slot v-else name="action" />
    </header>

    <div class="px-5 pb-5 sm:px-6 sm:pb-6">
      <slot />
    </div>
  </section>
</template>

<script setup>
defineProps({
  kicker: { type: String, default: '' },
  title: { type: String, required: true },
  description: { type: String, default: '' },
  /** RouterLink target; renders the action link when provided. */
  to: { type: [String, Object], default: null },
  actionLabel: { type: String, default: 'View' },
})
</script>
