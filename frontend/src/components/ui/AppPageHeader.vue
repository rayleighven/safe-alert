<template>
  <header class="flex flex-col gap-4">
    <nav v-if="$slots.breadcrumb || breadcrumb" class="flex flex-wrap items-center gap-2 text-sm font-medium text-ink-muted" aria-label="Breadcrumb">
      <slot name="breadcrumb">
        <template v-for="(crumb, index) in breadcrumb" :key="crumb.label">
          <router-link v-if="crumb.to" :to="crumb.to" class="rounded-sm transition-colors hover:text-navy">{{ crumb.label }}</router-link>
          <span v-else class="text-ink">{{ crumb.label }}</span>
          <span v-if="index < breadcrumb.length - 1" class="text-line-strong" aria-hidden="true">/</span>
        </template>
      </slot>
    </nav>

    <div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <div class="min-w-0 max-w-2xl">
        <h1 class="break-words text-[1.75rem] font-bold leading-tight tracking-tight text-ink">{{ title }}</h1>
        <p v-if="description" class="mt-1.5 break-words text-base leading-relaxed text-ink-muted">{{ description }}</p>
        <slot name="meta" />
      </div>
      <div v-if="$slots.actions" class="flex flex-wrap items-center gap-2.5">
        <slot name="actions" />
      </div>
    </div>

    <slot />
  </header>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
  /** [{ label, to }] — the last crumb is rendered as plain text. */
  breadcrumb: { type: Array, default: () => [] },
})
</script>
