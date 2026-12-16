<template>
  <ResidentDashboard
    v-if="role === 'Resident'"
    :households="households"
    :centers="centers"
    :announcements="announcements"
    :hazard-maps="hazardMaps"
    :is-loading="isLoading"
    :load-warning="loadWarning"
  />
  <div v-else class="space-y-6 pb-6">
    <!-- Breadcrumb & Page Header -->
    <AppPageHeader
      title="Preparedness dashboard"
      :description="locationDescription + (updatedAt ? ' · Updated ' + updatedAt : '')"
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Dashboard' }]"
    >
      <template #actions>
        <AppButton variant="secondary" to="/reports">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3" />
          </svg>
          <span>View reports</span>
        </AppButton>
        <AppButton v-if="canCreateHousehold" to="/households/new">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>New household</span>
        </AppButton>
      </template>

      <div v-if="roleDescription" class="flex w-fit max-w-full items-start gap-2 rounded-md border border-navy-line bg-navy-soft px-3.5 py-2.5 text-sm text-navy">
        <svg class="mt-0.5 h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
        <span>{{ roleDescription }}</span>
      </div>
    </AppPageHeader>

    <!-- Urgent Advisory Banner -->
    <section
      v-if="urgentAnnouncement"
      class="flex flex-col gap-4 rounded-lg border border-ochre-line border-l-[3px] border-l-ochre bg-ochre-soft p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5"
      aria-label="Important system updates"
    >
      <div class="flex items-start gap-3.5">
        <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-md border border-ochre-line bg-surface text-ochre" aria-hidden="true">
          <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" />
          </svg>
        </span>
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <AppBadge tone="ochre" dot>Advisory active</AppBadge>
            <p class="text-base font-semibold text-ink">{{ urgentAnnouncement.title }}</p>
          </div>
          <p class="mt-1 line-clamp-2 text-sm leading-relaxed text-ink-secondary">{{ urgentAnnouncement.body }}</p>
        </div>
      </div>
      <AppButton variant="secondary" to="/announcements" class="shrink-0">
        <span>View updates</span>
      </AppButton>
    </section>

    <!-- 4 Key Readiness Metrics Cards (each opens the matching page) -->
    <section class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Readiness metrics">
      <component
        :is="metric.to ? RouterLink : 'article'"
        v-for="metric in metrics"
        :key="metric.label"
        :to="metric.to || undefined"
        class="group relative flex flex-col overflow-hidden rounded-lg border border-line bg-surface p-5 transition-[border-color,box-shadow,transform] duration-150 ease-out"
        :class="metric.to
          ? 'cursor-pointer hover:-translate-y-0.5 hover:border-line-strong hover:shadow-card-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]'
          : 'hover:border-line-strong'"
      >
        <div class="flex items-start justify-between gap-3">
          <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">{{ metric.label }}</p>
          <span :class="metric.iconClass" class="flex h-10 w-10 shrink-0 items-center justify-center rounded-md border transition-transform duration-150 group-hover:-translate-y-0.5">
            <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" :d="metric.iconPath" />
            </svg>
          </span>
        </div>
        <p class="mt-4 text-[2rem] font-bold leading-none tracking-tight text-ink tabular-nums">{{ metric.value }}</p>
        <p class="mt-2 text-sm leading-snug text-ink-muted">{{ metric.detail }}</p>
        <p v-if="metric.to" class="mt-auto inline-flex items-center gap-1 pt-4 text-sm font-semibold text-navy transition-colors group-hover:text-navy-strong">
          View <span aria-hidden="true">→</span>
        </p>
      </component>
    </section>

    <AppAlert v-if="loadWarning" tone="ochre" role="status">
      {{ loadWarning }}
    </AppAlert>

    <!-- Readiness Analytics Section -->
    <section class="grid gap-5 xl:grid-cols-2" aria-label="Readiness analytics">
      <!-- CART Priority Distribution Donut -->
      <article class="min-w-0 rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="flex items-start justify-between gap-3 border-b border-line pb-4">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">Household vulnerability distribution</h2>
            <p class="mt-0.5 text-sm text-ink-muted">Auto-computed on verified household assessments</p>
          </div>
          <AppBadge tone="ok" dot>Live</AppBadge>
        </div>

        <div v-if="canViewVulnerabilityDetails && assessedHouseholdCount" class="mt-6 flex flex-col items-center gap-6 sm:flex-row sm:justify-around">
          <!-- Circular Donut Chart -->
          <div
            class="relative h-44 w-44 shrink-0 rounded-full"
            :style="{ background: priorityDistributionGradient }"
            role="img"
            :aria-label="priorityChartLabel"
          >
            <div class="absolute inset-7 flex flex-col items-center justify-center rounded-full bg-surface text-center">
              <span class="text-3xl font-bold tracking-tight text-ink tabular-nums">{{ assessedHouseholdCount }}</span>
              <span class="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-faint">Assessed</span>
            </div>
          </div>

          <!-- Priority Legend Breakdown -->
          <ul class="w-full max-w-xs space-y-1">
            <li
              v-for="item in priorityLegend"
              :key="item.label"
              class="flex items-center justify-between gap-4 rounded-md px-2 py-2 text-sm transition-colors hover:bg-sunken"
            >
              <span class="flex items-center gap-2.5 text-ink-secondary">
                <span :class="item.dot" class="h-2.5 w-2.5 shrink-0 rounded-full" aria-hidden="true" />
                <span class="font-medium">{{ item.label }} vulnerability</span>
              </span>
              <div class="flex items-baseline gap-2">
                <span class="font-semibold text-ink tabular-nums">{{ item.count }}</span>
                <span class="text-xs text-ink-faint tabular-nums">
                  ({{ assessedHouseholdCount ? Math.round((item.count / assessedHouseholdCount) * 100) : 0 }}%)
                </span>
              </div>
            </li>
            <li class="border-t border-line pt-3 text-right text-xs text-ink-faint">
              {{ unassessedCount }} household(s) not yet assessed
            </li>
          </ul>
        </div>
        <p v-else class="mt-6 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
          {{ canViewVulnerabilityDetails ? 'No assessed household records yet.' : 'Household vulnerability analytics are not available for this role.' }}
        </p>
      </article>

      <!-- Vulnerability by Purok Breakdown -->
      <article class="min-w-0 rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="border-b border-line pb-4">
          <h2 class="text-lg font-semibold tracking-tight text-ink">Vulnerability by purok</h2>
          <p class="mt-0.5 text-sm text-ink-muted">Assessed households grouped by recorded purok zone</p>
        </div>

        <div v-if="canViewVulnerabilityDetails && purokStats.length" class="mt-6 space-y-4">
          <div
            v-for="group in purokStats"
            :key="group.name"
            class="grid grid-cols-[5.5rem_minmax(0,1fr)_2.5rem] items-center gap-3"
          >
            <span class="break-words text-sm font-medium leading-snug text-ink-secondary sm:truncate" :title="group.name">{{ group.name }}</span>
            <div
              class="h-2.5 overflow-hidden rounded-full bg-line"
              role="img"
              :aria-label="`${group.name}: ${group.high} high, ${group.medium} medium, ${group.low} low priority`"
            >
              <div class="flex h-full overflow-hidden rounded-full transition-[width] duration-300" :style="{ width: `${(group.total / maxPurokCount) * 100}%` }">
                <span class="bg-danger transition-[width]" :style="{ width: `${(group.high / group.total) * 100}%` }" title="High" />
                <span class="bg-ochre transition-[width]" :style="{ width: `${(group.medium / group.total) * 100}%` }" title="Medium" />
                <span class="bg-ok transition-[width]" :style="{ width: `${(group.low / group.total) * 100}%` }" title="Low" />
              </div>
            </div>
            <span class="text-right text-sm font-semibold text-ink tabular-nums">{{ group.total }}</span>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 text-xs text-ink-muted">
            <div class="flex items-center gap-4">
              <span class="flex items-center gap-1.5 font-medium"><i class="h-2 w-2 rounded-full bg-danger" aria-hidden="true" />High</span>
              <span class="flex items-center gap-1.5 font-medium"><i class="h-2 w-2 rounded-full bg-ochre" aria-hidden="true" />Medium</span>
              <span class="flex items-center gap-1.5 font-medium"><i class="h-2 w-2 rounded-full bg-ok" aria-hidden="true" />Low</span>
            </div>
            <span class="text-ink-faint">Total: {{ assessedHouseholdCount }} households</span>
          </div>
        </div>
        <p v-else class="mt-6 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
          {{ canViewVulnerabilityDetails ? 'Purok analytics will appear when assessed households are available.' : 'Household vulnerability details are not available for this role.' }}
        </p>
      </article>
    </section>

    <!-- Operational Section: Maps and Evacuation Centers -->
    <section class="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]" aria-label="Hazard maps and evacuation centers">
      <!-- Hazard Exposure Maps -->
      <article class="min-w-0 rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="flex items-start justify-between gap-3 border-b border-line pb-4">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">Hazard exposure maps</h2>
            <p class="mt-0.5 text-sm text-ink-muted">Project NOAH references and flood/surge overlays</p>
          </div>
          <router-link to="/hazard-maps" class="sa-tap-inline shrink-0 rounded-sm text-sm font-semibold text-navy transition-colors hover:text-navy-strong">
            View all maps →
          </router-link>
        </div>

        <div v-if="hazardMaps.length" class="mt-2 divide-y divide-line">
          <article
            v-for="hazardMap in hazardMaps.slice(0, 3)"
            :key="hazardMap.map_id"
            class="flex min-w-0 flex-col gap-3 py-3 sm:flex-row sm:items-center sm:gap-3.5"
          >
            <div class="flex min-w-0 items-center gap-3.5 sm:flex-1">
              <div
                v-if="hazardMap.map_image"
                class="group/img relative h-14 w-16 shrink-0 cursor-pointer overflow-hidden rounded-md border border-line"
                title="Click to preview full map"
                @click="openMapPreview(hazardMap)"
              >
                <MediaImage :src="hazardMap.map_image" alt="" class="h-full w-full object-cover transition-transform duration-300 group-hover/img:scale-105" />
                <div class="absolute inset-0 flex items-center justify-center bg-[rgba(16,26,36,0.55)] text-white opacity-0 transition-opacity duration-150 group-hover/img:opacity-100">
                  <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                  </svg>
                </div>
              </div>
              <span v-else class="flex h-14 w-16 shrink-0 items-center justify-center rounded-md border border-navy-line bg-navy-soft text-[11px] font-semibold text-navy">
                {{ hazardMap.hazard_type }}
              </span>
              <div class="min-w-0 flex-1 cursor-pointer" @click="openMapPreview(hazardMap)">
                <p class="break-words text-sm font-semibold text-ink transition-colors hover:text-navy sm:truncate">{{ hazardMap.map_title }}</p>
                <p class="mt-0.5 text-xs text-ink-muted">{{ hazardMap.hazard_type }} · {{ hazardMap.source }}</p>
              </div>
            </div>
            <div class="flex flex-wrap items-center gap-3.5 sm:flex-nowrap">
              <button
                type="button"
                class="inline-flex min-h-10 shrink-0 items-center justify-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 text-xs font-semibold text-ink-secondary transition-colors hover:border-ink-faint hover:bg-sunken"
                title="Preview full map"
                @click="openMapPreview(hazardMap)"
              >
                <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                </svg>
                <span>Preview</span>
              </button>
              <router-link
                v-if="isInteractiveNoahMap(hazardMap)"
                :to="{ name: 'hazard-map-interactive', params: { id: hazardMap.map_id } }"
                class="inline-flex min-h-10 shrink-0 items-center justify-center rounded-md border border-ok-line bg-ok-soft px-3 text-xs font-semibold text-ok transition-colors hover:bg-ok-line"
              >
                Open map
              </router-link>
              <a
                v-else-if="hazardMap.map_url"
                :href="hazardMap.map_url"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex min-h-10 shrink-0 items-center justify-center rounded-md border border-navy-line bg-navy-soft px-3 text-xs font-semibold text-navy transition-colors hover:bg-navy-line"
              >
                Open link
              </a>
            </div>
          </article>
          <p v-if="hazardMapTotal > 3" class="pt-3 text-right text-xs text-ink-faint">
            +{{ hazardMapTotal - 3 }} more map reference(s) available
          </p>
        </div>
        <p v-else class="mt-4 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
          No hazard maps have been added for this area yet.
        </p>
      </article>

      <!-- Evacuation Centers Occupancy -->
      <article class="min-w-0 rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="flex items-start justify-between gap-3 border-b border-line pb-4">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">Evacuation centers</h2>
            <p class="mt-0.5 text-sm text-ink-muted">Live capacity and occupancy tracking</p>
          </div>
          <router-link to="/evacuation-centers" class="sa-tap-inline shrink-0 rounded-sm text-sm font-semibold text-navy transition-colors hover:text-navy-strong">
            Manage centers →
          </router-link>
        </div>

        <div v-if="activeCentersList.length" class="mt-4 space-y-4">
          <div
            v-for="center in activeCentersList.slice(0, 5)"
            :key="center.center_id"
            class="space-y-2"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0">
                <p class="break-words text-sm font-semibold text-ink sm:truncate">{{ center.name }}</p>
                <p class="mt-0.5 break-words text-xs text-ink-muted sm:truncate">{{ center.address }}</p>
              </div>
              <div class="shrink-0 text-right">
                <span class="text-sm font-semibold text-ink tabular-nums">
                  {{ formatNumber(center.current_occupancy) }} / {{ formatNumber(center.capacity) }}
                </span>
                <span class="ml-1 text-xs font-medium text-ink-faint">({{ capacityPercentage(center) }}%)</span>
              </div>
            </div>
            <AppProgress
              :value="capacityPercentage(center)"
              :label="`${center.name}: ${center.current_occupancy} of ${center.capacity} occupants`"
            />
          </div>
        </div>
        <p v-else class="mt-4 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
          No active evacuation centers are available.
        </p>
      </article>
    </section>

    <!-- Operational Updates, Quick Actions & SMS Staging -->
    <section class="grid items-start gap-5 xl:grid-cols-[1.15fr_0.85fr]" aria-label="Recent updates and quick actions">
      <!-- Recent System Updates Feed -->
      <article class="min-w-0 rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="flex items-start justify-between gap-3 border-b border-line pb-4">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">Recent system updates</h2>
            <p class="mt-0.5 text-sm text-ink-muted">Announcements, warnings, and SMS broadcast activity</p>
          </div>
          <router-link to="/announcements" class="sa-tap-inline shrink-0 rounded-sm text-sm font-semibold text-navy transition-colors hover:text-navy-strong">
            All updates →
          </router-link>
        </div>

        <ul v-if="recentUpdates.length" class="mt-2 divide-y divide-line">
          <li v-for="item in recentUpdates" :key="item.id" class="flex gap-3 py-3.5 first:pt-3">
            <span :class="item.iconClass" class="flex h-9 w-9 shrink-0 items-center justify-center rounded-md ring-1" aria-hidden="true">
              <DashboardActionIcon :name="item.icon" class="h-[18px] w-[18px]" />
            </span>
            <div class="min-w-0 flex-1">
              <p class="text-sm font-semibold text-ink">{{ item.title }}</p>
              <p class="mt-0.5 line-clamp-2 text-sm leading-relaxed text-ink-muted">{{ item.detail }}</p>
              <p class="mt-1 text-xs font-medium text-ink-faint">{{ relativeTime(item.date) }}</p>
            </div>
          </li>
        </ul>
        <p v-else class="mt-4 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
          No recent announcements or SMS broadcasts.
        </p>
      </article>

      <div class="space-y-5">
        <!-- Quick Actions Shortcuts -->
        <article class="rounded-lg border border-line bg-surface p-5 sm:p-6">
          <h2 class="text-lg font-semibold tracking-tight text-ink">Quick actions</h2>
          <p class="mt-0.5 text-sm text-ink-muted">Operational shortcuts for {{ authStore.user?.role }}</p>
          <div class="mt-4 grid gap-2.5 sm:grid-cols-2">
            <router-link
              v-for="action in quickActions"
              :key="action.label"
              :to="action.to"
              class="group flex min-h-tap items-center gap-3 rounded-md border border-line p-3 transition-colors duration-150 hover:border-navy-line hover:bg-navy-soft"
            >
              <span :class="action.iconClass" class="flex h-9 w-9 shrink-0 items-center justify-center rounded-md ring-1" aria-hidden="true">
                <DashboardActionIcon :name="action.icon" class="h-[18px] w-[18px]" />
              </span>
              <span class="text-sm font-semibold text-ink-secondary group-hover:text-navy">{{ action.label }}</span>
            </router-link>
          </div>
        </article>

        <!-- Recent SMS Broadcasts -->
        <article v-if="hasSmsAccess" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
          <div class="flex items-center justify-between gap-3 border-b border-line pb-3">
            <div>
              <h2 class="text-lg font-semibold tracking-tight text-ink">Recent SMS broadcasts</h2>
              <p class="mt-0.5 text-sm text-ink-muted">Latest emergency texts sent to this barangay</p>
            </div>
            <AppBadge tone="navy">{{ smsTotal }} total</AppBadge>
          </div>

          <div v-if="recentBroadcasts.length" class="mt-3 space-y-3">
            <div
              v-for="broadcast in recentBroadcasts"
              :key="broadcast.sms_id"
              class="rounded-md border border-line bg-sunken p-3.5"
            >
              <p class="text-sm font-semibold text-ink">{{ broadcast.subject }}</p>
              <p class="mt-1 text-xs leading-relaxed text-ink-muted">
                {{ broadcast.recipient_type }} · {{ broadcast.sent_at ? 'Sent' : 'Created' }} {{ relativeTime(broadcast.sent_at || broadcast.created_at) }} ·
                <span class="font-semibold text-ok">{{ broadcast.sent_count }} delivered</span> of {{ broadcast.total_recipients }}
              </p>
              <AppButton size="sm" to="/sms-notifications" class="mt-3">
                Open broadcast
              </AppButton>
            </div>
          </div>
          <p v-else class="mt-4 rounded-md border border-line bg-sunken px-4 py-6 text-center text-sm text-ink-muted">
            No SMS broadcasts have been sent yet.
          </p>
        </article>
      </div>
    </section>

    <!-- Top High Priority Households Table -->
    <section v-if="canViewVulnerabilityDetails" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
      <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
        <div>
          <h2 class="text-lg font-semibold tracking-tight text-ink">Highest vulnerability households</h2>
          <p class="mt-0.5 text-sm text-ink-muted">Top households flagged for pre-emptive disaster evacuation</p>
        </div>
        <router-link to="/households" class="sa-tap-inline rounded-sm text-sm font-semibold text-navy transition-colors hover:text-navy-strong">
          View all households →
        </router-link>
      </div>

      <div v-if="topPriorityHouseholds.length" class="sa-table-scroll mt-4 overflow-x-auto">
        <table class="w-full min-w-[600px] text-left text-sm">
          <thead class="border-b border-line bg-sunken text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">
            <tr>
              <th scope="col" class="px-3 py-3">Household #</th>
              <th scope="col" class="px-3 py-3">Head of family</th>
              <th scope="col" class="px-3 py-3">Purok</th>
              <th scope="col" class="px-3 py-3">Vulnerability level</th>
              <th scope="col" class="px-3 py-3 text-right font-normal text-ink-faint" :title="CONFIDENCE_TOOLTIP">
                {{ CONFIDENCE_LABEL }}
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <tr
              v-for="household in topPriorityHouseholds"
              :key="household.household_id"
              class="cursor-pointer transition-colors hover:bg-sunken focus-visible:bg-sunken focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              tabindex="0"
              @click="openHousehold(household)"
              @keydown.enter="openHousehold(household)"
            >
              <td class="px-3 py-3 font-semibold text-ink">{{ household.household_number }}</td>
              <td class="px-3 py-3 text-ink-secondary">{{ household.head_of_family }}</td>
              <td class="px-3 py-3 text-ink-muted">{{ household.purok }}</td>
              <td class="px-3 py-3">
                <AppBadge :tone="priorityTone(household.evacuation_priority)">{{ vulnerabilityLabel(household.evacuation_priority) }}</AppBadge>
              </td>
              <td class="px-3 py-3 text-right font-medium text-ink-muted tabular-nums" :title="CONFIDENCE_TOOLTIP">{{ confidenceLabel(household.priority_score) }}</td>
            </tr>
          </tbody>
        </table>
        <p class="mt-3 text-xs leading-relaxed text-ink-muted">{{ CONFIDENCE_EXPLANATION }}</p>
      </div>
      <p v-else class="mt-4 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
        No assessed households yet.
      </p>
    </section>

    <!-- Quick Map Preview Modal Lightbox -->
    <Teleport to="body">
      <div
        v-if="previewMap"
        class="sa-modal-overlay sa-modal-overlay--centered fixed inset-0 z-50 flex items-center justify-center bg-[rgba(16,26,36,0.72)] p-3 sm:p-6"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dashboard-map-preview-title"
        @click.self="closeMapPreview"
      >
        <section class="flex h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-[var(--sa-shadow-2)]">
          <!-- Modal Header -->
          <header class="flex items-center justify-between gap-4 border-b border-line px-5 py-3.5">
            <div class="flex min-w-0 items-center gap-3">
              <AppBadge :tone="hazardTone(previewMap.hazard_type)" class="shrink-0">{{ previewMap.hazard_type }}</AppBadge>
              <div class="min-w-0">
                <h2 id="dashboard-map-preview-title" class="truncate text-lg font-semibold text-ink">{{ previewMap.map_title }}</h2>
                <p class="text-xs text-ink-muted">Source: {{ previewMap.source }} · Official hazard reference</p>
              </div>
            </div>
            <button
              type="button"
              class="flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-ink-muted transition-colors hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              aria-label="Close preview"
              @click="closeMapPreview"
            >
              <span aria-hidden="true" class="text-2xl leading-none">&times;</span>
            </button>
          </header>

          <!-- Modal Body / Map Image Display -->
          <div class="relative flex flex-1 flex-col items-center justify-center overflow-auto bg-navy-strong/95 p-4">
            <div v-if="previewMap.map_image" class="relative flex max-h-full max-w-full items-center justify-center">
              <MediaImage
                :src="previewMap.map_image"
                :alt="`${previewMap.map_title} high resolution map preview`"
                class="max-h-[62vh] w-auto max-w-full rounded-md object-contain ring-1 ring-white/10"
              />
            </div>
            <div v-else class="max-w-md rounded-lg border border-line bg-surface p-8 text-center">
              <div class="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-md border border-navy-line bg-navy-soft text-navy">
                <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" />
                </svg>
              </div>
              <h3 class="text-base font-semibold text-ink">Map graphic not attached</h3>
              <p class="mt-1 text-sm leading-relaxed text-ink-muted">
                This entry is cataloged as a digital reference. You can launch the interactive GIS layer or visit the source repository.
              </p>
            </div>

            <!-- Severity Legend Pill in Preview -->
            <div class="mt-3 flex items-center gap-4 rounded-full border border-white/15 bg-[rgba(16,26,36,0.8)] px-4 py-1.5 text-xs text-white">
              <span class="text-[11px] font-semibold uppercase tracking-[0.08em] text-white/70">Severity</span>
              <span class="flex items-center gap-1.5 font-medium"><span class="h-2.5 w-2.5 rounded-sm bg-[#facc15]" aria-hidden="true" /> Low</span>
              <span class="flex items-center gap-1.5 font-medium"><span class="h-2.5 w-2.5 rounded-sm bg-[#fb923c]" aria-hidden="true" /> Medium</span>
              <span class="flex items-center gap-1.5 font-medium"><span class="h-2.5 w-2.5 rounded-sm bg-[#ef4444]" aria-hidden="true" /> High</span>
            </div>
          </div>

          <!-- Modal Footer Details & Navigation Options -->
          <footer class="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-surface px-5 py-3.5">
            <div class="min-w-0 max-w-md">
              <p v-if="previewMap.description" class="line-clamp-2 text-sm leading-relaxed text-ink-secondary">
                {{ previewMap.description }}
              </p>
              <p v-else class="text-sm text-ink-faint">
                Official hazard boundary data verified for Baclayon, Bohol.
              </p>
            </div>

            <div class="flex flex-wrap items-center gap-2.5">
              <AppButton variant="secondary" @click="closeMapPreview">Close preview</AppButton>

              <AppButton v-if="previewMap.map_url" variant="ghost" :href="previewMap.map_url" target="_blank" rel="noopener noreferrer">
                <span>Open external link</span>
                <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
                  <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
                  <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
                </svg>
              </AppButton>

              <AppButton v-if="isInteractiveNoahMap(previewMap)" variant="ochre" :to="{ name: 'hazard-map-interactive', params: { id: previewMap.map_id } }" @click="closeMapPreview">
                <span>Launch interactive map</span>
                <span aria-hidden="true">→</span>
              </AppButton>
            </div>
          </footer>
        </section>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as householdsApi from '@/services/householdsApi'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import * as announcementsApi from '@/services/announcementsApi'
import * as mapsApi from '@/services/mapsApi'
import * as dashboardApi from '@/services/dashboardApi'
import { listResults } from '@/services/api'
import { NOAH_HAZARD_LAYERS } from '@/services/noahHazardLayers'
import {
  CONFIDENCE_EXPLANATION,
  CONFIDENCE_LABEL,
  CONFIDENCE_TOOLTIP,
  confidenceLabel,
  vulnerabilityLabel,
} from '@/services/vulnerability'
import ResidentDashboard from '@/components/dashboard/ResidentDashboard.vue'
import MediaImage from '@/components/MediaImage.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppProgress from '@/components/ui/AppProgress.vue'
import DashboardActionIcon from '@/components/dashboard/DashboardActionIcon.vue'

const authStore = useAuthStore()
const router = useRouter()
const households = ref([])
const centers = ref([])
const announcements = ref([])
const hazardMaps = ref([])
const smsNotifications = ref([])
const summary = ref(null)
const previewMap = ref(null)
const updatedAt = ref('')
const loadIssues = ref([])
const isLoading = ref(true)

const role = computed(() => authStore.user?.role)
const roleDescriptions = {
  'Barangay Secretary': 'Coordinate barangay readiness, household records, and emergency updates.',
  'BDRRMC Chairperson': 'Keep evacuation centers and hazard maps current, publish advisories, and send emergency SMS broadcasts.',
  'MDRRMO Officer': 'Monitor municipal-level readiness information across both barangays.',
  'Barangay Kagawad/Tanod': 'Review field assessments and evacuation center readiness.',
  'Barangay Healthworker': 'Review household vulnerability information for your assigned purok.',
  Resident: 'Review evacuation information and public safety updates for your household.',
}
const roleDescription = computed(() => roleDescriptions[role.value] || '')
const locationDescription = computed(() => {
  if (role.value === 'MDRRMO Officer') {
    return 'Baclayon, Bohol · All barangays'
  }
  const barangay = authStore.user?.barangay_name
  return barangay ? `Baclayon, Bohol · Barangay ${barangay}` : 'Municipality of Baclayon, Bohol · All barangays'
})
const canCreateHousehold = computed(() => role.value === 'Barangay Secretary')
const canViewHouseholds = computed(() => [
  'Barangay Secretary', 'Barangay Kagawad/Tanod', 'Barangay Healthworker', 'BDRRMC Chairperson', 'MDRRMO Officer', 'Resident',
].includes(role.value))
const canViewVulnerabilityDetails = computed(() => [
  'Barangay Secretary', 'Barangay Kagawad/Tanod', 'Barangay Healthworker', 'BDRRMC Chairperson', 'MDRRMO Officer',
].includes(role.value))
// SMS broadcasts are not part of the Barangay Healthworker's workspace: the
// nav entry, the dashboard cards and the quick action are hidden for that role.
const hasSmsAccess = computed(() => !['Resident', 'Barangay Healthworker'].includes(role.value))
const canSendSms = computed(() => ['Barangay Secretary', 'BDRRMC Chairperson', 'Barangay Kagawad/Tanod'].includes(role.value))
const canManageAnnouncements = computed(() => ['Barangay Secretary', 'MDRRMO Officer', 'BDRRMC Chairperson'].includes(role.value))
const canViewReports = computed(() => [
  'Barangay Secretary', 'Barangay Kagawad/Tanod', 'Barangay Healthworker', 'BDRRMC Chairperson', 'MDRRMO Officer', 'Resident',
].includes(role.value))

const householdCount = computed(() => summary.value?.households?.total ?? households.value.length)
const priorityCounts = computed(() => summary.value?.households?.by_priority ?? {
  High: households.value.filter((household) => household.evacuation_priority === 'High').length,
  Medium: households.value.filter((household) => household.evacuation_priority === 'Medium').length,
  Low: households.value.filter((household) => household.evacuation_priority === 'Low').length,
})
const assessedHouseholdCount = computed(() => (
  summary.value?.households?.assessed
  ?? priorityCounts.value.High + priorityCounts.value.Medium + priorityCounts.value.Low
))
const unassessedCount = computed(() => (
  summary.value?.households?.unassessed
  ?? households.value.filter((household) => !household.evacuation_priority).length
))
const topPriorityHouseholds = computed(() => {
  if (summary.value?.top_priority_households) return summary.value.top_priority_households
  return households.value
    .filter((household) => household.evacuation_priority)
    .slice()
    .sort((a, b) => (Number(b.priority_score) || 0) - (Number(a.priority_score) || 0))
    .slice(0, 10)
})
const totalResidents = computed(() => (
  summary.value?.households?.total_members
  ?? households.value.reduce((total, household) => total + (Number(household.total_members) || 0), 0)
))
const activeCentersList = computed(() => centers.value.filter((center) => center.status === 'Active'))
const activeCenters = computed(() => summary.value?.evacuation_centers?.active ?? activeCentersList.value.length)
const totalCapacity = computed(() => summary.value?.evacuation_centers?.capacity
  ?? activeCentersList.value.reduce((total, center) => total + (Number(center.capacity) || 0), 0))
const occupiedCapacity = computed(() => summary.value?.evacuation_centers?.occupancy
  ?? activeCentersList.value.reduce((total, center) => total + (Number(center.current_occupancy) || 0), 0))
const capacityUsed = computed(() => {
  if (summary.value?.evacuation_centers) return summary.value.evacuation_centers.utilization
  return totalCapacity.value ? Math.min(100, Math.round((occupiedCapacity.value / totalCapacity.value) * 100)) : null
})
const deliveryStats = computed(() => {
  if (summary.value?.sms) {
    const sms = summary.value.sms
    return {
      delivered: sms.delivered,
      failed: sms.failed,
      simulated: sms.simulated,
      rate: sms.delivery_rate,
    }
  }
  const logs = smsNotifications.value.flatMap((notification) => notification.logs || [])
  const delivered = logs.filter((log) => log.delivery_status === 'Delivered').length
  const failed = logs.filter((log) => log.delivery_status === 'Failed').length
  const simulated = logs.filter((log) => log.delivery_status === 'Simulated').length
  const decided = delivered + failed
  return { delivered, failed, simulated, rate: decided ? Math.round((delivered / decided) * 1000) / 10 : null }
})
const smsTotal = computed(() => summary.value?.sms?.broadcasts ?? smsNotifications.value.length)
const hazardMapTotal = computed(() => summary.value?.hazard_maps?.total ?? hazardMaps.value.length)

const metrics = computed(() => [
  {
    label: 'Households encoded',
    // Each metric opens the page it summarises.
    to: canViewHouseholds.value ? { name: 'households' } : null,
    value: canViewHouseholds.value ? formatNumber(householdCount.value) : '—',
    detail: canViewHouseholds.value ? `${formatNumber(assessedHouseholdCount.value)} classified by CART` : 'Not available for this role',
    iconClass: 'bg-navy-soft text-navy ring-navy-line',
    iconPath: 'm3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6',
  },
  {
    label: 'High-vulnerability households',
    to: canViewHouseholds.value ? { name: 'households', query: { priority: 'High' } } : null,
    value: canViewHouseholds.value ? formatNumber(priorityCounts.value.High) : '—',
    detail: canViewHouseholds.value ? `${householdCount.value ? ((priorityCounts.value.High / householdCount.value) * 100).toFixed(1) : 0}% of encoded households` : 'Not available for this role',
    iconClass: 'bg-danger-soft text-danger ring-danger-line',
    iconPath: 'M12 3 4.5 6v5.5c0 4.5 3.1 7.7 7.5 9.5 4.4-1.8 7.5-5 7.5-9.5V6L12 3Zm0 5v5m0 3h.01',
  },
  {
    label: 'Evacuation capacity used',
    to: { name: 'evacuation-centers' },
    value: capacityUsed.value === null ? '—' : `${capacityUsed.value}%`,
    detail: totalCapacity.value ? `${formatNumber(occupiedCapacity.value)} of ${formatNumber(totalCapacity.value)} places occupied` : `${activeCenters.value} active center(s) · capacity not recorded`,
    iconClass: 'bg-ochre-soft text-ochre ring-ochre-line',
    iconPath: 'M4 20h16M6 20V8l6-4 6 4v12m-9-8h.01M12 12h.01m3 0h.01m-6 4h.01m3 0h.01m3 0h.01',
  },
  {
    label: 'SMS delivery rate',
    to: hasSmsAccess.value ? { name: 'sms-notifications' } : null,
    value: hasSmsAccess.value && deliveryStats.value.rate !== null ? `${deliveryStats.value.rate}%` : '—',
    detail: hasSmsAccess.value ? `${deliveryStats.value.delivered} delivered · ${deliveryStats.value.failed} failed${deliveryStats.value.simulated ? ` · ${deliveryStats.value.simulated} simulated` : ''}` : 'Not available for this role',
    iconClass: 'bg-ok-soft text-ok ring-ok-line',
    iconPath: 'M4 5h16v11H8l-4 4V5Zm4 4h8m-8 3h5',
  },
])

const priorityLegend = computed(() => [
  { label: vulnerabilityLabel('High'), count: priorityCounts.value.High, dot: 'bg-danger' },
  { label: vulnerabilityLabel('Medium'), count: priorityCounts.value.Medium, dot: 'bg-ochre' },
  { label: vulnerabilityLabel('Low'), count: priorityCounts.value.Low, dot: 'bg-ok' },
])
const priorityDistributionGradient = computed(() => {
  const total = assessedHouseholdCount.value
  if (!total) return 'conic-gradient(#e4e0d8 0% 100%)'
  const highEnd = priorityCounts.value.High / total * 100
  const mediumEnd = highEnd + priorityCounts.value.Medium / total * 100
  return `conic-gradient(#a61e23 0% ${highEnd}%, #a34a06 ${highEnd}% ${mediumEnd}%, #12704f ${mediumEnd}% 100%)`
})
const priorityChartLabel = computed(() => `Vulnerability distribution: ${priorityCounts.value.High} high, ${priorityCounts.value.Medium} moderate, ${priorityCounts.value.Low} low`)

const purokStats = computed(() => {
  if (summary.value?.households?.puroks) {
    return summary.value.households.puroks
      .slice()
      .sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }))
      .slice(0, 8)
  }
  const groups = new Map()
  for (const household of households.value) {
    if (!household.evacuation_priority) continue
    const purok = household.purok || 'Unassigned'
    if (!groups.has(purok)) groups.set(purok, { name: purok, high: 0, medium: 0, low: 0, total: 0 })
    const group = groups.get(purok)
    const key = household.evacuation_priority.toLowerCase()
    if (key in group) {
      group[key] += 1
      group.total += 1
    }
  }
  return [...groups.values()].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true })).slice(0, 8)
})
const maxPurokCount = computed(() => Math.max(1, ...purokStats.value.map((group) => group.total)))

const urgentAnnouncement = computed(() => announcements.value.find((announcement) => {
  const urgent = (announcement.categories || []).some((category) => ['Emergency', 'Alert'].includes(category.category))
  const notExpired = !announcement.expires_at || new Date(announcement.expires_at) > new Date()
  return urgent && notExpired
}) || null)
const recentBroadcasts = computed(() => smsNotifications.value.slice(0, 3))
const recentUpdates = computed(() => [
  ...announcements.value.map((announcement) => ({
    id: `announcement-${announcement.announcement_id}`,
    title: announcement.title,
    detail: announcement.body,
    date: announcement.created_at,
    icon: 'announcement',
    iconClass: 'bg-ochre-soft text-ochre ring-ochre-line',
  })),
  ...smsNotifications.value.map((notification) => ({
    id: `sms-${notification.sms_id}`,
    title: `${notification.subject} · ${notification.status}`,
    detail: `${notification.recipient_type} recipients · ${notification.sent_count} sent · ${notification.failed_count} failed`,
    date: notification.created_at,
    icon: 'message',
    iconClass: 'bg-info-soft text-info ring-info-line',
  })),
].filter((item) => item.date).sort((a, b) => new Date(b.date) - new Date(a.date)).slice(0, 5))

const quickActions = computed(() => {
  const actions = []
  if (canCreateHousehold.value) actions.push({ label: 'Add household', to: '/households/new', icon: 'home', iconClass: 'bg-navy-soft text-navy ring-navy-line' })
  if (canManageAnnouncements.value) actions.push({ label: 'Post announcement', to: '/announcements/new', icon: 'announcement', iconClass: 'bg-ochre-soft text-ochre ring-ochre-line' })
  if (canSendSms.value) actions.push({ label: 'Send SMS alert', to: '/sms-notifications', icon: 'message', iconClass: 'bg-info-soft text-info ring-info-line' })
  if (role.value === 'Barangay Kagawad/Tanod') actions.push({ label: 'Update center occupancy', to: '/evacuation-centers', icon: 'building', iconClass: 'bg-ochre-soft text-ochre ring-ochre-line' })
  if (role.value === 'Barangay Secretary') actions.push({ label: 'Manage accounts', to: '/accounts', icon: 'users', iconClass: 'bg-navy-soft text-navy ring-navy-line' })
  if (canViewReports.value) actions.push({ label: 'Generate reports', to: '/reports', icon: 'report', iconClass: 'bg-sunken text-ink-muted ring-line' })
  return actions
})

const loadWarning = computed(() => loadIssues.value.length ? `Some dashboard data could not be loaded: ${loadIssues.value.join(', ')}.` : '')

function formatNumber(value) {
  return new Intl.NumberFormat().format(Number(value) || 0)
}

function formatDate(value) {
  if (!value) return ''
  return new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(new Date(value))
}

function relativeTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Recently'
  const minutes = Math.max(0, Math.floor((Date.now() - date.getTime()) / 60000))
  if (minutes < 1) return 'Just now'
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} hr${hours === 1 ? '' : 's'} ago`
  const days = Math.floor(hours / 24)
  return `${days} day${days === 1 ? '' : 's'} ago`
}

function capacityPercentage(center) {
  const capacity = Number(center.capacity) || 0
  return capacity ? Math.min(100, Math.round((Number(center.current_occupancy || 0) / capacity) * 100)) : 0
}

function isInteractiveNoahMap(hazardMap) {
  return hazardMap.source === 'Project NOAH' && Boolean(NOAH_HAZARD_LAYERS[hazardMap.hazard_type])
}

// Badge tones for the shared AppBadge component.
function priorityTone(priority) {
  if (priority === 'High') return 'danger'
  if (priority === 'Medium') return 'ochre'
  return 'ok'
}

// priority_score is the prototype CART training-leaf share; it is not a validated risk probability.
// (0–100), not a household risk percentage — see services/vulnerability.js.
function openHousehold(household) {
  router.push({ name: 'household-detail', params: { id: household.household_id } })
}

function openMapPreview(map) {
  previewMap.value = map
}

function closeMapPreview() {
  previewMap.value = null
}

function handleKeydown(event) {
  if (event.key === 'Escape' && previewMap.value) {
    closeMapPreview()
  }
}

function hazardTone(hazardType) {
  const map = {
    Flood: 'info',
    'Storm Surge': 'info',
    Landslide: 'ochre',
    Earthquake: 'danger',
  }
  return map[hazardType] || 'neutral'
}

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})

onMounted(async () => {
  window.addEventListener('keydown', handleKeydown)

  // Aggregates come from one SQL-backed endpoint; the lists below are only the
  // small, visible slices the dashboard renders (never whole tables).
  const requests = {
    summary: dashboardApi.getDashboardSummary(),
    centers: evacuationCentersApi.listCenters({ page_size: 10 }),
    announcements: announcementsApi.listAnnouncements({ page_size: 10 }),
    hazardMaps: mapsApi.listHazardMaps({ page_size: 10 }),
  }
  if (role.value === 'Resident') {
    requests.households = householdsApi.listHouseholds({ page_size: 1 })
  }
  if (hasSmsAccess.value) {
    requests.sms = announcementsApi.listSmsNotifications({ page_size: 5 })
  }

  const keys = Object.keys(requests)
  const results = await Promise.allSettled(Object.values(requests))
  const byKey = Object.fromEntries(keys.map((key, index) => [key, results[index]]))

  loadIssues.value = []
  if (byKey.summary.status === 'fulfilled') summary.value = byKey.summary.value.data
  else loadIssues.value.push('dashboard summary')

  if (byKey.centers.status === 'fulfilled') centers.value = listResults(byKey.centers.value)
  else loadIssues.value.push('evacuation centers')

  if (byKey.announcements.status === 'fulfilled') announcements.value = listResults(byKey.announcements.value)
  else loadIssues.value.push('announcements')

  if (byKey.hazardMaps.status === 'fulfilled') hazardMaps.value = listResults(byKey.hazardMaps.value)
  else loadIssues.value.push('hazard maps')

  if (byKey.households?.status === 'fulfilled') households.value = listResults(byKey.households.value)
  else if (byKey.households) loadIssues.value.push('households')

  if (byKey.sms?.status === 'fulfilled') smsNotifications.value = listResults(byKey.sms.value)
  else if (byKey.sms) loadIssues.value.push('SMS broadcasts')

  isLoading.value = false
  updatedAt.value = formatDate(new Date())
})
</script>
