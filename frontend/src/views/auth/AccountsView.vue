<template>
  <div class="min-w-0 space-y-6 pb-6">
    <AppPageHeader
      title="Barangay accounts"
      :description="`Authorized staff and resident accounts registered under ${barangayName}.`"
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Accounts' }]"
    >
      <template #actions>
        <div class="flex flex-wrap items-center gap-2.5">
          <AppButton type="button" variant="secondary" @click="openResidentForm">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M18 7.5v3m0 0v3m0-3h3m-3 0h-3m-2.25-4.125a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0ZM3 19.235v-.11a6.375 6.375 0 0 1 12.75 0v.109A12.318 12.318 0 0 1 9.374 21c-2.331 0-4.512-.645-6.374-1.766Z" />
            </svg>
            <span>Add resident account</span>
          </AppButton>
          <AppButton type="button" @click="openCreateForm">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            <span>Add account</span>
          </AppButton>
        </div>
      </template>
    </AppPageHeader>

    <!-- Account-type tabs + Filter toolbar -->
    <div class="space-y-3">
      <div class="flex flex-wrap items-center gap-2" role="tablist" aria-label="Account type">
        <button
          v-for="tab in ROLE_TABS"
          :key="tab.id"
          type="button"
          role="tab"
          :aria-selected="roleGroup === tab.id"
          :class="roleGroup === tab.id
            ? 'border-navy bg-navy-soft text-navy ring-1 ring-navy-line'
            : 'border-line bg-surface text-ink-secondary hover:border-line-strong hover:bg-sunken'"
          class="inline-flex min-h-11 items-center gap-2 rounded-lg border px-3.5 py-2 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          @click="roleGroup = tab.id"
        >
          <span>{{ tab.label }}</span>
          <span
            :class="roleGroup === tab.id ? 'bg-surface text-navy' : 'bg-sunken text-ink-secondary'"
            class="rounded-full px-2 py-0.5 text-xs font-bold tabular-nums"
          >
            {{ roleCounts[tab.countKey] ?? 0 }}
          </span>
        </button>
      </div>

      <div class="flex flex-col gap-3 rounded-lg border border-line bg-surface p-3 sm:flex-row sm:flex-wrap sm:items-center sm:p-4">
        <div class="relative w-full min-w-0 sm:min-w-[15rem] sm:flex-1">
          <label for="accounts-search" class="sr-only">Search accounts</label>
          <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3.5 text-ink-faint" aria-hidden="true">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" />
            </svg>
          </span>
          <input
            id="accounts-search"
            v-model="search"
            type="search"
            placeholder="Search name, username, or purok…"
            aria-label="Search accounts"
            class="h-11 w-full rounded-md border border-line-strong bg-surface pl-10 pr-3.5 text-sm font-medium text-ink placeholder:text-ink-faint transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)]"
          />
        </div>

        <div class="grid w-full grid-cols-2 gap-2.5 sm:flex sm:w-auto sm:items-center">
          <div class="min-w-0 sm:w-44">
            <label for="accounts-purok-filter" class="sr-only">Filter accounts by purok</label>
            <AppSelect
              field-id="accounts-purok-filter"
              v-model="purokFilter"
              aria-label="Filter accounts by purok"
              class="!h-11 text-sm font-medium"
            >
              <option value="">All puroks</option>
              <option v-for="purok in availablePuroks" :key="purok" :value="purok">{{ purok }}</option>
            </AppSelect>
          </div>
          <div class="min-w-0 sm:w-40">
            <label for="accounts-status-filter" class="sr-only">Filter accounts by status</label>
            <AppSelect
              field-id="accounts-status-filter"
              v-model="statusFilter"
              aria-label="Filter accounts by status"
              class="!h-11 text-sm font-medium"
            >
              <option value="">All statuses</option>
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
              <option value="Archived">Archived</option>
            </AppSelect>
          </div>
        </div>

        <AppButton
          v-if="hasFilters"
          type="button"
          variant="ghost"
          size="sm"
          class="w-full sm:w-auto"
          @click="resetFilters"
        >
          Reset
        </AppButton>
      </div>
    </div>

    <div v-if="isLoading" class="overflow-hidden rounded-lg border border-line bg-surface" role="status" aria-label="Loading accounts">
      <div class="flex gap-6 border-b border-line bg-sunken px-5 py-3">
        <AppSkeleton v-for="index in 4" :key="index" height="0.75rem" width="6rem" />
      </div>
      <div v-for="row in 5" :key="row" class="flex items-center justify-between gap-6 border-b border-line px-5 py-4 last:border-0">
        <div class="flex items-center gap-3">
          <AppSkeleton height="2.25rem" width="2.25rem" rounded="full" />
          <div class="space-y-1.5">
            <AppSkeleton height="0.875rem" width="9rem" />
            <AppSkeleton height="0.75rem" width="12rem" />
          </div>
        </div>
        <AppSkeleton class="hidden sm:block" height="0.875rem" width="8rem" />
        <AppSkeleton class="hidden md:block" height="0.875rem" width="5rem" />
        <AppSkeleton height="1.5rem" width="4.5rem" rounded="full" />
      </div>
    </div>
    <AppAlert v-else-if="errorMessage" tone="danger">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ errorMessage }}</span>
        <AppButton type="button" variant="secondary" size="sm" @click="refreshAccounts">Try again</AppButton>
      </div>
    </AppAlert>
    <AppCard v-else as="div" padding="none" class="overflow-hidden">
      <!-- Phones: one scannable card per account, with the role, purok, and
           status controls kept in view instead of off to the right of a table. -->
      <div class="md:hidden">
        <ul v-if="filteredAccounts.length" class="divide-y divide-line">
          <li v-for="account in filteredAccounts" :key="account.user_id" class="min-w-0 p-4">
            <div class="flex items-start gap-3">
              <div class="flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-navy-soft text-xs font-bold text-navy">
                <MediaImage v-if="account.avatar" :src="account.avatar" alt="" class="h-full w-full object-cover"><template #fallback>{{ initials(account) }}</template></MediaImage>
                <span v-else>{{ initials(account) }}</span>
              </div>
              <div class="min-w-0 flex-1">
                <button
                  v-if="account.role === 'Resident' && account.resident_household_id"
                  type="button"
                  class="flex min-h-11 w-full flex-col items-start justify-center rounded-sm text-left font-semibold text-ink hover:text-navy focus-visible:outline-2 focus-visible:outline-navy"
                  :aria-expanded="expandedHouseholdUserId === account.user_id"
                  :aria-label="`${expandedHouseholdUserId === account.user_id ? 'Hide' : 'View'} household members for ${account.username}`"
                  @click="toggleHouseholdMembers(account)"
                >
                  <span class="break-words">{{ account.first_name || account.last_name ? `${account.first_name} ${account.last_name}`.trim() : account.username }}</span>
                  <span class="mt-0.5 text-xs font-medium text-navy">{{ expandedHouseholdUserId === account.user_id ? 'Hide household members' : 'View household members' }}</span>
                </button>
                <p v-else class="break-words font-semibold text-ink">{{ account.first_name || account.last_name ? `${account.first_name} ${account.last_name}`.trim() : account.username }}</p>
                <p class="mt-0.5 break-all text-xs text-ink-muted">
                  <span>@{{ account.username }}</span>
                  <template v-if="account.email">
                    <span aria-hidden="true"> &middot; </span>
                    <a :href="`mailto:${account.email}`" class="hover:text-navy hover:underline">{{ account.email }}</a>
                  </template>
                </p>
              </div>
            </div>

            <dl class="mt-3 grid grid-cols-2 gap-3 border-t border-line pt-3">
              <div class="min-w-0">
                <dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Role</dt>
                <dd class="mt-1 break-words text-sm text-ink-secondary">{{ account.role }}</dd>
              </div>
              <div class="min-w-0">
                <dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Assigned purok</dt>
                <dd class="mt-1">
                  <template v-if="account.role === 'Barangay Healthworker'">
                    <label class="sr-only" :for="`mobile-purok-${account.user_id}`">Assigned purok for {{ account.username }}</label>
                    <select
                      :id="`mobile-purok-${account.user_id}`"
                      :value="account.assigned_purok || ''"
                      :disabled="savingPurokId === account.user_id || account.status === 'Archived'"
                      class="min-h-10 w-full rounded-md border border-line-strong bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink-secondary focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] disabled:cursor-not-allowed disabled:bg-sunken"
                      @change="handlePurokChange(account, $event)"
                    >
                      <option value="" disabled>Select purok</option>
                      <option v-for="purok in purokChoicesFor(account)" :key="purok" :value="purok">{{ purok }}</option>
                    </select>
                  </template>
                  <span v-else class="break-words text-sm text-ink-secondary">{{ account.assigned_purok || '—' }}</span>
                </dd>
              </div>
              <div class="col-span-2 min-w-0">
                <dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Status</dt>
                <dd class="mt-1">
                  <AppBadge
                    v-if="account.role === 'Barangay Secretary'"
                    :tone="statusTone(account.status)"
                    dot
                    title="The Barangay Secretary account must stay active"
                  >
                    {{ account.status }}
                  </AppBadge>
                  <template v-else>
                    <label class="sr-only" :for="`mobile-status-${account.user_id}`">Account status for {{ account.username }}</label>
                    <select
                      :id="`mobile-status-${account.user_id}`"
                      :value="account.status"
                      :disabled="savingStatusId === account.user_id || account.status === 'Archived'"
                      :title="account.status === 'Archived'
                        ? 'Archived accounts are restored from the Archives page'
                        : ''"
                      :class="statusClass(account.status)"
                      class="min-h-10 max-w-full cursor-pointer rounded-full border-0 px-3 py-1.5 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] disabled:cursor-not-allowed"
                      @change="handleStatusChange(account, $event)"
                    >
                      <option>Active</option>
                      <option>Inactive</option>
                      <option v-if="account.status === 'Archived'" disabled>Archived</option>
                    </select>
                  </template>
                </dd>
              </div>
            </dl>

            <div v-if="expandedHouseholdUserId === account.user_id" class="mt-3 rounded-lg border border-line bg-sunken/80 p-3">
              <p v-if="loadingHouseholdUserId === account.user_id" class="text-sm text-ink-secondary" role="status">Loading household members…</p>
              <div v-else-if="householdMemberErrors[account.user_id]" class="flex flex-wrap items-center gap-2 text-sm text-ochre-strong" role="status">
                <span>{{ householdMemberErrors[account.user_id] }}</span>
                <button type="button" class="rounded-md px-2 font-semibold underline underline-offset-2" @click="loadHouseholdMembers(account)">Try again</button>
              </div>
              <ul v-else-if="householdMembersByUser[account.user_id]?.length" class="grid gap-2 sm:grid-cols-2">
                <li v-for="member in householdMembersByUser[account.user_id]" :key="member.member_id" class="rounded-lg border border-line bg-surface px-3 py-2.5">
                  <span class="block text-sm font-semibold text-ink">{{ member.full_name }}</span>
                  <span class="mt-0.5 block text-xs text-ink-secondary">{{ member.relationship || 'Household member' }}<span v-if="member.age !== null && member.age !== undefined"> · {{ member.age }} years old</span></span>
                </li>
              </ul>
              <p v-else class="text-sm text-ink-secondary">No household members are recorded for this account.</p>
            </div>
          </li>
        </ul>
        <div v-else class="p-4">
          <AppEmptyState
            :title="hasFilters ? 'No matching accounts' : roleGroup === 'staff' ? 'No barangay staff accounts yet' : 'No accounts found'"
            :description="hasFilters ? 'Try clearing or adjusting your search or filter selections.' : 'Create a barangay staff or resident account to get started.'"
          >
            <template #icon>
              <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 19.128a9.38 9.38 0 0 0 2.625.372 9.337 9.337 0 0 0 4.121-.952 4.125 4.125 0 0 0-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 0 1 8.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0 1 11.964-3.07M12 6.375a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0Zm8.25 2.25a2.625 2.625 0 1 1-5.25 0 2.625 2.625 0 0 1 5.25 0Z" />
              </svg>
            </template>
            <template #action>
              <AppButton v-if="hasFilters" type="button" variant="secondary" size="sm" @click="resetFilters">Reset filters</AppButton>
              <AppButton v-else type="button" size="sm" @click="openCreateForm">Add account</AppButton>
            </template>
          </AppEmptyState>
        </div>
      </div>

      <div class="sa-table-scroll hidden overflow-x-auto md:block" :class="isPageLoading ? 'opacity-60 transition-opacity' : ''">
        <table class="w-full min-w-[700px] text-left text-sm">
          <thead class="border-b border-line bg-sunken text-xs font-semibold uppercase tracking-[0.08em] text-ink-muted">
            <tr>
              <th scope="col" class="px-5 py-3.5">Account</th>
              <th scope="col" class="px-5 py-3.5">Role</th>
              <th scope="col" class="px-5 py-3.5">Assigned purok</th>
              <th scope="col" class="px-5 py-3.5">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <template v-for="account in filteredAccounts" :key="account.user_id">
            <tr class="transition-colors hover:bg-sunken/70">
              <td class="px-5 py-4">
                <div class="flex items-center gap-3">
                  <div class="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full bg-navy-soft text-xs font-bold text-navy">
                    <MediaImage v-if="account.avatar" :src="account.avatar" alt="" class="h-full w-full object-cover"><template #fallback>{{ initials(account) }}</template></MediaImage>
                    <span v-else>{{ initials(account) }}</span>
                  </div>
                  <div class="min-w-0">
                    <button
                      v-if="account.role === 'Resident' && account.resident_household_id"
                      type="button"
                      class="inline-flex min-h-10 flex-col items-start justify-center rounded-sm text-left font-semibold text-ink hover:text-navy focus-visible:outline-2 focus-visible:outline-navy"
                      :aria-expanded="expandedHouseholdUserId === account.user_id"
                      :aria-label="`${expandedHouseholdUserId === account.user_id ? 'Hide' : 'View'} household members for ${account.username}`"
                      @click="toggleHouseholdMembers(account)"
                    >
                      <span>{{ account.first_name || account.last_name ? `${account.first_name} ${account.last_name}`.trim() : account.username }}</span>
                      <span class="mt-0.5 block text-xs font-medium text-navy">{{ expandedHouseholdUserId === account.user_id ? 'Hide household members' : 'View household members' }}</span>
                    </button>
                    <p v-else class="font-semibold text-ink">{{ account.first_name || account.last_name ? `${account.first_name} ${account.last_name}`.trim() : account.username }}</p>
                    <p class="mt-0.5 text-xs text-ink-muted">
                      <span>@{{ account.username }}</span>
                      <template v-if="account.email">
                        <span aria-hidden="true"> &middot; </span>
                        <a :href="`mailto:${account.email}`" class="hover:text-navy hover:underline">{{ account.email }}</a>
                      </template>
                    </p>
                  </div>
                </div>
              </td>
              <td class="px-5 py-4 text-ink-secondary">{{ account.role }}</td>
              <td class="px-5 py-4 text-ink-secondary">
                <template v-if="account.role === 'Barangay Healthworker'">
                  <label class="sr-only" :for="`purok-${account.user_id}`">Assigned purok for {{ account.username }}</label>
                  <select
                    :id="`purok-${account.user_id}`"
                    :value="account.assigned_purok || ''"
                    :disabled="savingPurokId === account.user_id || account.status === 'Archived'"
                    class="min-h-9 rounded-md border border-line-strong bg-surface px-2.5 py-1 text-xs font-semibold text-ink-secondary transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] disabled:cursor-not-allowed disabled:bg-sunken"
                    @change="handlePurokChange(account, $event)"
                  >
                    <option value="" disabled>Select purok</option>
                    <option v-for="purok in purokChoicesFor(account)" :key="purok" :value="purok">{{ purok }}</option>
                  </select>
                </template>
                <span v-else>{{ account.assigned_purok || '—' }}</span>
              </td>
              <td class="px-5 py-4">
                <template v-if="account.role === 'Barangay Secretary'">
                  <AppBadge
                    :tone="statusTone(account.status)"
                    dot
                    title="The Barangay Secretary account must stay active"
                  >
                    {{ account.status }}
                  </AppBadge>
                </template>
                <template v-else>
                  <label class="sr-only" :for="`status-${account.user_id}`">Account status for {{ account.username }}</label>
                  <select
                    :id="`status-${account.user_id}`"
                    :value="account.status"
                    :disabled="savingStatusId === account.user_id || account.status === 'Archived'"
                    :title="account.status === 'Archived'
                      ? 'Archived accounts are restored from the Archives page'
                      : ''"
                    :class="statusClass(account.status)"
                    class="min-h-9 cursor-pointer rounded-full border-0 px-3 py-1 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] disabled:cursor-not-allowed"
                    @change="handleStatusChange(account, $event)"
                  >
                    <option>Active</option>
                    <option>Inactive</option>
                    <option v-if="account.status === 'Archived'" disabled>Archived</option>
                  </select>
                </template>
              </td>
            </tr>
            <tr v-if="expandedHouseholdUserId === account.user_id" class="bg-sunken/80">
              <td colspan="4" class="px-5 py-4">
                <p v-if="loadingHouseholdUserId === account.user_id" class="text-sm text-ink-secondary" role="status">Loading household members…</p>
                <div v-else-if="householdMemberErrors[account.user_id]" class="flex flex-wrap items-center gap-3 text-sm text-ochre-strong" role="status">
                  <span>{{ householdMemberErrors[account.user_id] }}</span>
                  <button type="button" class="min-h-10 rounded-md px-2 font-semibold underline underline-offset-2" @click="loadHouseholdMembers(account)">Try again</button>
                </div>
                <ul v-else-if="householdMembersByUser[account.user_id]?.length" class="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  <li v-for="member in householdMembersByUser[account.user_id]" :key="member.member_id" class="rounded-lg border border-line bg-surface px-3 py-2.5">
                    <span class="block text-sm font-semibold text-ink">{{ member.full_name }}</span>
                    <span class="mt-0.5 block text-xs text-ink-secondary">{{ member.relationship || 'Household member' }}<span v-if="member.age !== null && member.age !== undefined"> · {{ member.age }} years old</span></span>
                  </li>
                </ul>
                <p v-else class="text-sm text-ink-secondary">No household members are recorded for this account.</p>
              </td>
            </tr>
            </template>
            <tr v-if="filteredAccounts.length === 0">
              <td colspan="4" class="p-6">
                <AppEmptyState
                  :title="hasFilters ? 'No matching accounts' : roleGroup === 'staff' ? 'No barangay staff accounts yet' : 'No accounts found'"
                  :description="hasFilters ? 'Try clearing or adjusting your search or filter selections.' : 'Create a barangay staff or resident account to get started.'"
                >
                  <template #icon>
                    <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M15 19.128a9.38 9.38 0 0 0 2.625.372 9.337 9.337 0 0 0 4.121-.952 4.125 4.125 0 0 0-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 0 1 8.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0 1 11.964-3.07M12 6.375a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0Zm8.25 2.25a2.625 2.625 0 1 1-5.25 0 2.625 2.625 0 0 1 5.25 0Z" />
                    </svg>
                  </template>
                  <template #action>
                    <AppButton v-if="hasFilters" type="button" variant="secondary" size="sm" @click="resetFilters">Reset filters</AppButton>
                    <AppButton v-else type="button" size="sm" @click="openCreateForm">Add account</AppButton>
                  </template>
                </AppEmptyState>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-sunken/70 px-5 py-3 text-sm text-ink-secondary">
        <span v-if="isPageLoading" class="inline-flex items-center gap-2 font-medium text-navy" role="status">
          <span class="h-3.5 w-3.5 animate-spin rounded-full border-2 border-navy border-t-transparent" aria-hidden="true" />
          Loading page {{ page }}...
        </span>
        <span v-else class="tabular-nums">Showing {{ pageStart }}&ndash;{{ pageEnd }} of {{ totalCount }} account(s)</span>

        <div v-if="totalPages > 1" class="flex items-center gap-2">
          <AppButton
            type="button"
            variant="secondary"
            size="sm"
            :disabled="page <= 1 || isPageLoading"
            @click="goToPage(page - 1)"
          >
            Previous
          </AppButton>
          <span class="tabular-nums">Page {{ page }} of {{ totalPages }}</span>
          <AppButton
            type="button"
            variant="secondary"
            size="sm"
            :disabled="page >= totalPages || isPageLoading"
            @click="goToPage(page + 1)"
          >
            Next
          </AppButton>
        </div>
      </div>
    </AppCard>

    <!-- Create Staff Account Modal -->
    <AppModal
      v-if="showCreateForm"
      title="Add barangay account"
      :description="`The account will automatically be assigned to ${barangayName}.`"
      size="lg"
      @close="showCreateForm = false"
    >
      <form class="space-y-5" @submit.prevent="handleCreateAccount">
        <div class="grid gap-4 sm:grid-cols-2">
          <AppInput
            v-model="newAccount.first_name"
            label="First name"
            autocomplete="given-name"
          />
          <AppInput
            v-model="newAccount.last_name"
            label="Last name"
            autocomplete="family-name"
          />
          <AppInput
            v-model="newAccount.username"
            label="Username (suggested, editable)"
            placeholder="e.g. rdelacruz"
            hint="Suggested from the name. Leave it blank to let the system generate one."
            @input="usernameManuallyEdited = true"
          />
          <AppInput
            v-model="newAccount.email"
            label="Email"
            type="email"
            required
            autocomplete="email"
          />
          <AppInput
            :model-value="newAccount.contact_number"
            label="Contact number"
            type="tel"
            inputmode="tel"
            required
            placeholder="e.g. 09171234567"
            hint="Digits only (spaces, +, - and parentheses are allowed). Used when this account is a center's contact person."
            @update:model-value="newAccount.contact_number = sanitizeContactNumber($event)"
          />
          <AppSelect v-model="newAccount.role" label="Role" required>
            <option v-for="role in staffRoles" :key="role" :value="role">{{ role }}</option>
          </AppSelect>
          <div class="sm:col-span-2">
            <AppSelect field-id="staff-purok" v-model="purokChoice" label="Assigned purok" required>
              <option disabled value="">Select a purok</option>
              <option v-for="purok in purokOptions" :key="purok" :value="purok">{{ purok }}</option>
              <option :value="NEW_PUROK">+ Add a new purok…</option>
            </AppSelect>
            <div v-if="purokChoice === NEW_PUROK" class="mt-3">
              <AppInput
                field-id="staff-new-purok"
                v-model="newPurok"
                label="New purok"
                required
                placeholder="e.g. Purok 12"
                hint="It becomes available for households and other accounts."
              />
            </div>
          </div>
          <p class="sm:col-span-2 rounded-lg border border-line bg-sunken px-3.5 py-2.5 text-xs text-ink-muted">
            New accounts are active when created. You can set an account to inactive later from the accounts list.
          </p>
          <fieldset class="sm:col-span-2">
            <legend class="mb-2 text-sm font-semibold text-ink-secondary">Deliver generated credentials</legend>
            <div class="grid gap-3 sm:grid-cols-2">
              <label class="credential-option" :class="newAccount.credential_delivery === 'email' ? 'credential-option-selected' : ''">
                <input v-model="newAccount.credential_delivery" type="radio" value="email" class="mt-0.5" />
                <span><strong>Email credentials</strong><small>Send the username and generated password to the account email.</small></span>
              </label>
              <label class="credential-option" :class="newAccount.credential_delivery === 'screen' ? 'credential-option-selected' : ''">
                <input v-model="newAccount.credential_delivery" type="radio" value="screen" class="mt-0.5" />
                <span><strong>Show once on screen</strong><small>Display the generated password once after account creation.</small></span>
              </label>
            </div>
          </fieldset>
        </div>
        <AppAlert v-if="createError" tone="danger">{{ createError }}</AppAlert>
        <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" size="sm" @click="showCreateForm = false">Cancel</AppButton>
          <AppButton type="submit" :loading="isCreating" :disabled="isCreating" size="sm">
            {{ isCreating ? 'Creating...' : 'Create account' }}
          </AppButton>
        </div>
      </form>
    </AppModal>

    <!-- Create Resident Account Modal -->
    <AppModal
      v-if="showResidentCreateForm"
      title="Create resident account"
      :description="`Link the account to a household in ${barangayName}.`"
      size="md"
      @close="showResidentCreateForm = false"
    >
      <form class="space-y-5" @submit.prevent="handleCreateResidentAccount">
        <div class="grid gap-4">
          <div>
            <AppInput
              v-model="residentSearch"
              label="Find household"
              type="search"
              placeholder="Search household #, head of family, or purok…"
              class="mb-2.5"
            />
            <AppSelect field-id="resident-household" v-model="newResident.household_id" label="Household" required>
              <option value="" disabled>Select a household</option>
              <option v-for="household in filteredResidentCandidates" :key="household.household_id" :value="household.household_id">
                {{ household.household_number }} — {{ household.head_of_family }} ({{ household.purok }})
              </option>
            </AppSelect>
            <p v-if="isLoadingCandidates" class="mt-1.5 text-xs text-ink-muted">Loading households…</p>
            <p v-else-if="residentCandidates.length === 0" class="mt-1.5 text-xs text-ink-muted">
              Every household already has a resident account. Register a new household first.
            </p>
            <p v-else-if="selectedHousehold" class="mt-1.5 text-xs text-ink-muted">
              Credentials go to the head of the family's email:
              <span v-if="selectedHousehold.head_email" class="font-medium text-ink-secondary">{{ selectedHousehold.head_email }}</span>
              <span v-else class="font-medium text-ochre-strong">
                none recorded on this household — add it on the household page first.
              </span>
            </p>
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <div>
              <span class="mb-1.5 block text-sm font-semibold text-ink-secondary">Username</span>
              <p class="rounded-md border border-line bg-sunken px-3.5 py-2.5 font-mono text-sm text-ink-secondary">
                {{ residentUsername || 'Select a household' }}
              </p>
              <p class="mt-1 text-xs text-ink-muted">Generated from the household number.</p>
            </div>
            <div>
              <span class="mb-1.5 block text-sm font-semibold text-ink-secondary">Head of family</span>
              <p class="rounded-md border border-line bg-sunken px-3.5 py-2.5 text-sm font-medium text-ink-secondary">
                {{ selectedHousehold?.head_of_family || 'Select a household' }}
              </p>
              <p class="mt-1 text-xs text-ink-muted">Pulled from the selected household record.</p>
            </div>
          </div>
          <fieldset>
            <legend class="mb-2 text-sm font-semibold text-ink-secondary">Deliver generated credentials</legend>
            <div class="grid gap-3 sm:grid-cols-2">
              <label class="credential-option" :class="newResident.credential_delivery === 'email' ? 'credential-option-selected' : ''">
                <input v-model="newResident.credential_delivery" type="radio" value="email" class="mt-0.5" />
                <span><strong>Email credentials</strong><small>Send credentials to the resident’s email address.</small></span>
              </label>
              <label class="credential-option" :class="newResident.credential_delivery === 'screen' ? 'credential-option-selected' : ''">
                <input v-model="newResident.credential_delivery" type="radio" value="screen" class="mt-0.5" />
                <span><strong>Show once on screen</strong><small>Display the generated password once after creation.</small></span>
              </label>
            </div>
          </fieldset>
        </div>
        <AppAlert v-if="residentCreateError" tone="danger">{{ residentCreateError }}</AppAlert>
        <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" size="sm" @click="showResidentCreateForm = false">Cancel</AppButton>
          <AppButton type="submit" :loading="isCreatingResident" :disabled="isCreatingResident || residentCandidates.length === 0" size="sm">
            {{ isCreatingResident ? 'Creating...' : 'Create resident account' }}
          </AppButton>
        </div>
      </form>
    </AppModal>

    <AppModal v-if="credentialNotice" title="Account created" description="Record these credentials now. For security, this generated password will not be shown again. The user will be asked to choose their own password at first sign-in." size="md" @close="closeCredentialNotice">
        <AppAlert tone="ok" role="status">Credentials are shown once. Store them securely before closing this dialog.</AppAlert>
        <dl class="mt-5 overflow-hidden rounded-xl border border-line text-sm">
          <div class="border-b border-line bg-sunken px-4 py-3"><dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Username</dt><dd class="mt-1 font-mono font-semibold text-ink">{{ credentialNotice.username }}</dd></div>
          <div class="px-4 py-3"><dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Generated password</dt><dd class="mt-1 break-all font-mono font-semibold text-ink">{{ credentialNotice.password }}</dd></div>
        </dl>
        <AppAlert v-if="copyMessage" class="mt-3" tone="ok" role="status">{{ copyMessage }}</AppAlert>
        <div class="mt-6 flex flex-wrap justify-end gap-3">
          <AppButton type="button" variant="secondary" size="sm" @click="copyCredentials">Copy credentials</AppButton>
          <AppButton type="button" size="sm" @click="closeCredentialNotice">I have recorded it</AppButton>
        </div>
    </AppModal>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as authApi from '@/services/authApi'
import * as householdsApi from '@/services/householdsApi'
import { residentUsernamePreview, suggestStaffUsername } from '@/services/username'
import { confirmAction } from '@/services/confirm'
import { useAuthStore } from '@/stores/auth'
import MediaImage from '@/components/MediaImage.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const PAGE_SIZE = 50
const ROLE_TABS = [
  { id: 'staff', label: 'Barangay staff', countKey: 'staff' },
  { id: 'residents', label: 'Residents', countKey: 'residents' },
  { id: 'all', label: 'All accounts', countKey: 'total' },
]

const accounts = ref([])
const search = ref(typeof route.query.q === 'string' ? route.query.q : '')
const purokFilter = ref(typeof route.query.purok === 'string' ? route.query.purok : '')
const statusFilter = ref(typeof route.query.status === 'string' ? route.query.status : '')
const roleGroup = ref(ROLE_TABS.some((tab) => tab.id === route.query.tab) ? String(route.query.tab) : 'staff')
const roleCounts = ref({ total: 0, staff: 0, residents: 0 })
const page = ref(Math.max(1, Number(route.query.page) || 1))
const totalCount = ref(0)
const isPageLoading = ref(false)
const isLoading = ref(true)
const errorMessage = ref('')
const showCreateForm = ref(false)
const showResidentCreateForm = ref(false)
const isCreating = ref(false)
const createError = ref('')
const isCreatingResident = ref(false)
const residentCreateError = ref('')
const savingStatusId = ref(null)
const savingPurokId = ref(null)
const expandedHouseholdUserId = ref(null)
const loadingHouseholdUserId = ref(null)
const householdMembersByUser = ref({})
const householdMemberErrors = ref({})
const credentialNotice = ref(null)
const copyMessage = ref('')
const barangayName = computed(() => authStore.user?.barangay_name || 'your barangay')
// One Barangay Secretary exists per barangay (the account manager), so it is
// not offered here — and the API rejects creating a second one.
const staffRoles = ['BDRRMC Chairperson', 'Barangay Kagawad/Tanod', 'Barangay Healthworker']

// A contact number is digits, with the separators people actually type. Anything
// else is dropped as it is typed, so a letter never lands in the field.
function sanitizeContactNumber(value) {
  return (value || '').replace(/[^0-9+\-() ]/g, '')
}
const newAccount = reactive({
  username: '', first_name: '', last_name: '', email: '', contact_number: '', credential_delivery: 'email',
  role: 'Barangay Kagawad/Tanod',
})

// Assigned purok is a required choice for every official account.
const NEW_PUROK = '__new__'
const puroks = ref([])
const purokChoice = ref('')
const newPurok = ref('')
const purokOptions = computed(() => puroks.value)

// Resident account form: only households that still need an account are listed.
const residentCandidates = ref([])
const residentSearch = ref('')
const isLoadingCandidates = ref(false)
const newResident = reactive({ household_id: '', credential_delivery: 'email' })
const filteredResidentCandidates = computed(() => {
  const term = residentSearch.value.trim().toLowerCase()
  if (!term) return residentCandidates.value
  return residentCandidates.value.filter((household) => [household.household_number, household.head_of_family, household.purok]
    .some((value) => String(value || '').toLowerCase().includes(term)))
})
const usernameManuallyEdited = ref(false)
const selectedHousehold = computed(() => residentCandidates.value.find((household) => household.household_id === newResident.household_id) || null)
const residentUsername = computed(() => (
  selectedHousehold.value ? residentUsernamePreview(selectedHousehold.value.household_number) : ''
))
const availablePuroks = computed(() => [...new Set(puroks.value)].sort((a, b) => a.localeCompare(b, 'en', { numeric: true })))
const filteredAccounts = computed(() => accounts.value)
const hasFilters = computed(() => Boolean(search.value.trim() || purokFilter.value || statusFilter.value))
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / PAGE_SIZE)))
const pageStart = computed(() => (totalCount.value === 0 ? 0 : (page.value - 1) * PAGE_SIZE + 1))
const pageEnd = computed(() => Math.min(page.value * PAGE_SIZE, totalCount.value))

async function loadAccounts({ pageSpinner = false } = {}) {
  if (pageSpinner) isPageLoading.value = true
  errorMessage.value = ''
  try {
    const params = { page: page.value, page_size: PAGE_SIZE }
    const term = search.value.trim()
    if (term) params.search = term
    if (purokFilter.value) params.purok = purokFilter.value
    if (statusFilter.value) params.status = statusFilter.value
    if (roleGroup.value !== 'all') params.role_group = roleGroup.value
    const response = await authApi.listBarangayAccounts(params)
    accounts.value = response.data.results
    totalCount.value = response.data.count
  } catch (error) {
    // A bookmarked page that no longer exists (filters shrank the list) falls
    // back to page 1 instead of showing an error.
    if (error.response?.status === 404 && page.value > 1) {
      page.value = 1
      syncQuery()
      isLoading.value = false
      isPageLoading.value = false
      return loadAccounts({ pageSpinner: true })
    }
    accounts.value = []
    totalCount.value = 0
    errorMessage.value = 'Unable to load barangay accounts.'
  } finally {
    isLoading.value = false
    isPageLoading.value = false
  }
}

async function loadRoleCounts() {
  try {
    const params = {}
    const term = search.value.trim()
    if (term) params.search = term
    if (purokFilter.value) params.purok = purokFilter.value
    if (statusFilter.value) params.status = statusFilter.value
    const response = await authApi.listAccountRoleCounts(params)
    roleCounts.value = { total: 0, staff: 0, residents: 0, ...response.data }
  } catch {
    roleCounts.value = { total: 0, staff: 0, residents: 0 }
  }
}

async function refreshAccounts() {
  await Promise.all([loadAccounts(), loadRoleCounts()])
}

function goToPage(nextPage) {
  if (nextPage < 1 || nextPage > totalPages.value || nextPage === page.value) return
  page.value = nextPage
  syncQuery()
  loadAccounts({ pageSpinner: true })
}

// Filters and page live in the URL so a secretary can bookmark or refresh the
// exact view (role tab, search, purok, status, page).
function syncQuery() {
  const query = {}
  if (roleGroup.value !== 'staff') query.tab = roleGroup.value
  const term = search.value.trim()
  if (term) query.q = term
  if (purokFilter.value) query.purok = purokFilter.value
  if (statusFilter.value) query.status = statusFilter.value
  if (page.value > 1) query.page = String(page.value)
  router.replace({ query })
}

// Changing a filter or tab always starts again at page 1; typing is debounced
// so one request is made instead of one per keystroke.
let filterTimer = null
watch([search, purokFilter, statusFilter, roleGroup], () => {
  page.value = 1
  syncQuery()
  clearTimeout(filterTimer)
  filterTimer = setTimeout(() => {
    loadAccounts({ pageSpinner: true })
    loadRoleCounts()
  }, 250)
})

onMounted(async () => {
  try {
    const puroksResponse = await householdsApi.listPuroks()
    puroks.value = puroksResponse.data
  } catch {
    puroks.value = []
  }
  await refreshAccounts()
})

onBeforeUnmount(() => clearTimeout(filterTimer))

function openCreateForm() {
  showResidentCreateForm.value = false
  createError.value = ''
  showCreateForm.value = true
}

function resetFilters() {
  search.value = ''
  purokFilter.value = ''
  statusFilter.value = ''
}

async function openResidentForm() {
  showCreateForm.value = false
  showResidentCreateForm.value = true
  residentCreateError.value = ''
  residentSearch.value = ''
  await loadResidentCandidates()
}

async function loadResidentCandidates() {
  isLoadingCandidates.value = true
  try {
    const response = await householdsApi.listResidentCandidates()
    residentCandidates.value = response.data
  } catch {
    residentCandidates.value = []
    residentCreateError.value = 'Unable to load households. Please try again.'
  } finally {
    isLoadingCandidates.value = false
  }
}

// Keep the staff username in step with the name until the Secretary edits it.
watch(
  () => [newAccount.first_name, newAccount.last_name],
  () => {
    if (!usernameManuallyEdited.value) {
      newAccount.username = suggestStaffUsername(newAccount.first_name, newAccount.last_name)
    }
  },
)

function initials(account) {
  return `${account.first_name?.[0] || ''}${account.last_name?.[0] || ''}`.toUpperCase() || account.username.slice(0, 2).toUpperCase()
}

function statusClass(status) {
  return status === 'Active' ? 'bg-ok-soft text-ok' : status === 'Archived' ? 'bg-sunken text-ink-muted' : 'bg-ochre-soft text-ochre-strong'
}

function statusTone(status) {
  return status === 'Active' ? 'ok' : status === 'Archived' ? 'neutral' : 'ochre'
}

async function handleCreateAccount() {
  const assignedPurok = purokChoice.value === NEW_PUROK ? newPurok.value.trim() : purokChoice.value
  if (!assignedPurok) {
    createError.value = 'Choose the purok this account is assigned to.'
    return
  }
  if (!newAccount.email || !newAccount.email.trim()) {
    createError.value = 'Email is required when creating an account.'
    return
  }
  if (!newAccount.credential_delivery) {
    createError.value = 'Please select how to deliver credentials (email or screen).'
    return
  }
  const confirmed = await confirmAction({
    title: 'Create this account?',
    message: `${newAccount.first_name} ${newAccount.last_name} will get a ${newAccount.role} account for ${assignedPurok}.`,
    confirmLabel: 'Create account',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isCreating.value = true
  createError.value = ''
  try {
    // Status is not sent: a new account is always active, and can be set to
    // inactive later from the list.
    const response = await authApi.createBarangayAccount({
      ...newAccount,
      username: newAccount.username.trim(),
      first_name: newAccount.first_name.trim(),
      last_name: newAccount.last_name.trim(),
      email: newAccount.email.trim(),
      contact_number: newAccount.contact_number.trim(),
      assigned_purok: assignedPurok,
    })
    showCredentialNotice(response.data)
    if (!puroks.value.includes(assignedPurok)) {
      puroks.value = [...puroks.value, assignedPurok].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }))
    }
    // The list is paginated: refetch instead of assuming the new row is on the
    // current page (its username decides where it sorts).
    await refreshAccounts()
    usernameManuallyEdited.value = false
    Object.assign(newAccount, {
      username: '', first_name: '', last_name: '', email: '', contact_number: '', credential_delivery: 'email',
      role: 'Barangay Kagawad/Tanod',
    })
    purokChoice.value = ''
    newPurok.value = ''
    showCreateForm.value = false
  } catch (error) {
    const data = error.response?.data
    createError.value = typeof data === 'object' ? Object.values(data).flat().join(' ') : 'Unable to create the account.'
  } finally {
    isCreating.value = false
  }
}

async function handleCreateResidentAccount() {
  if (!newResident.household_id) {
    residentCreateError.value = 'Choose the household this resident belongs to.'
    return
  }
  if (!newResident.credential_delivery) {
    residentCreateError.value = 'Please select how to deliver credentials (email or screen).'
    return
  }
  const confirmed = await confirmAction({
    title: 'Create this resident account?',
    message: 'A login will be created for the selected household.',
    confirmLabel: 'Create account',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isCreatingResident.value = true
  residentCreateError.value = ''
  try {
    // No email is sent: the account uses the head of the family's email, which
    // is also where the credentials go.
    const response = await authApi.createResidentAccount({ ...newResident })
    showCredentialNotice(response.data)
    residentCandidates.value = residentCandidates.value.filter(
      (household) => household.household_id !== newResident.household_id,
    )
    // Refresh the (paginated) list and tab counts rather than pushing a row.
    await refreshAccounts()
    Object.assign(newResident, { household_id: '', credential_delivery: 'email' })
    showResidentCreateForm.value = false
  } catch (error) {
    const data = error.response?.data
    residentCreateError.value = data && typeof data === 'object' ? Object.values(data).flat().join(' ') : 'Unable to create the resident account.'
  } finally {
    isCreatingResident.value = false
  }
}

function showCredentialNotice(account) {
  if (!account.temporary_password) return
  credentialNotice.value = { username: account.username, password: account.temporary_password }
  copyMessage.value = ''
}

async function copyCredentials() {
  const credentials = `Username: ${credentialNotice.value.username}\nPassword: ${credentialNotice.value.password}`
  try {
    await navigator.clipboard.writeText(credentials)
    copyMessage.value = 'Credentials copied. Store them securely.'
  } catch {
    copyMessage.value = 'Copy is unavailable. Select and copy the credentials above.'
  }
}

function closeCredentialNotice() {
  credentialNotice.value = null
  copyMessage.value = ''
}

async function toggleHouseholdMembers(account) {
  if (expandedHouseholdUserId.value === account.user_id) {
    expandedHouseholdUserId.value = null
    return
  }
  expandedHouseholdUserId.value = account.user_id
  if (!householdMembersByUser.value[account.user_id]) {
    await loadHouseholdMembers(account)
  }
}

async function loadHouseholdMembers(account) {
  loadingHouseholdUserId.value = account.user_id
  householdMemberErrors.value = { ...householdMemberErrors.value, [account.user_id]: '' }
  try {
    const response = await householdsApi.getHousehold(account.resident_household_id)
    householdMembersByUser.value = {
      ...householdMembersByUser.value,
      [account.user_id]: (response.data.members || []).filter((member) => !member.is_archived),
    }
  } catch {
    householdMemberErrors.value = {
      ...householdMemberErrors.value,
      [account.user_id]: 'Household members could not be loaded.',
    }
  } finally {
    loadingHouseholdUserId.value = null
  }
}

async function handleStatusChange(account, event) {
  if (account.role === 'Barangay Secretary') {
    event.target.value = account.status
    return
  }
  const status = event.target.value
  if (status === account.status) return
  const confirmed = await confirmAction({
    title: status === 'Active' ? 'Activate this account?' : 'Deactivate this account?',
    message: status === 'Active'
      ? `${account.username} will be able to sign in again.`
      : `${account.username} will no longer be able to sign in.`,
    confirmLabel: status === 'Active' ? 'Activate' : 'Deactivate',
    confirmVariant: 'primary',
  })
  if (!confirmed) {
    event.target.value = account.status
    return
  }

  savingStatusId.value = account.user_id
  try {
    const response = await authApi.updateBarangayAccount(account.user_id, { status })
    Object.assign(account, response.data)
    // The tab counts are status-aware; a status filter also changes this page.
    await loadRoleCounts()
    if (statusFilter.value) await loadAccounts()
  } catch (error) {
    event.target.value = account.status
    errorMessage.value = error.response?.data?.status?.[0] || 'Unable to update the account status.'
  } finally {
    savingStatusId.value = null
  }
}

function purokChoicesFor(account) {
  const values = new Set(purokOptions.value)
  if (account.assigned_purok) values.add(account.assigned_purok)
  return [...values].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }))
}

async function handlePurokChange(account, event) {
  const purok = event.target.value
  if (!purok || purok === account.assigned_purok) return
  const confirmed = await confirmAction({
    title: 'Change assigned purok?',
    message: `${account.username} will be assigned to ${purok}. Their household edit access will follow this purok.`,
    confirmLabel: 'Change purok',
    confirmVariant: 'primary',
  })
  if (!confirmed) {
    event.target.value = account.assigned_purok || ''
    return
  }

  savingPurokId.value = account.user_id
  try {
    const response = await authApi.updateBarangayAccount(account.user_id, {
      assigned_purok: purok,
    })
    Object.assign(account, response.data)
    if (!puroks.value.includes(purok)) {
      puroks.value = [...puroks.value, purok].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }))
    }
  } catch (error) {
    event.target.value = account.assigned_purok || ''
    errorMessage.value = error.response?.data?.assigned_purok?.[0]
      || 'Unable to update the assigned purok.'
  } finally {
    savingPurokId.value = null
  }
}
</script>

<style scoped>
.credential-option {
  @apply flex min-h-20 cursor-pointer gap-3 rounded-md border border-line bg-surface p-3 text-sm text-ink-secondary transition-colors hover:border-navy-line hover:bg-navy-soft;
}

.credential-option-selected {
  @apply border-navy bg-navy-soft ring-1 ring-navy-line;
}

.credential-option strong, .credential-option small {
  @apply block;
}

.credential-option small {
  @apply mt-1 leading-5 text-ink-muted;
}
</style>
