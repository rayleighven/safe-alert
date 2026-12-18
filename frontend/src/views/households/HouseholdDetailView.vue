<template>
  <div class="space-y-6 pb-6">
    <AppAlert v-if="archiveError" tone="danger">{{ archiveError }}</AppAlert>
    <AppPageHeader
      v-if="!isLoading && household"
      :title="household.household_number"
      :description="`${household.head_of_family} · ${household.purok}`"
      :breadcrumb="[
        { label: 'SAFE-ALERT', to: { name: 'dashboard' } },
        { label: 'Household records', to: '/households' },
        { label: household.household_number },
      ]"
    >
      <template #actions>
        <template v-if="!isResident">
          <AppBadge v-if="household.evacuation_priority" :tone="priorityTone(household.evacuation_priority)">
            {{ vulnerabilityLabel(household.evacuation_priority) }} vulnerability
          </AppBadge>
          <AppBadge v-else tone="neutral">Not yet assessed</AppBadge>
        </template>
        <AppButton
          v-if="isSecretary"
          variant="secondary"
          :to="{ name: 'household-edit', params: { id: household.household_id } }"
        >
          Edit
        </AppButton>
        <AppButton v-if="isSecretary" variant="danger" @click="handleArchive">
          Archive
        </AppButton>
      </template>
    </AppPageHeader>

    <div v-if="isHealthworker" class="rounded-md border border-info-line bg-info-soft px-4 py-3 text-sm text-info">
      <span class="font-semibold">Your assigned purok: {{ assignedPurok }}.</span>
      <template v-if="!household">
        You can update health details only for households in this purok.
      </template>
      <template v-else-if="isHouseholdInAssignedPurok">
        You can update health details for this household.
      </template>
      <template v-else>
        This household is outside your assigned purok, so its records are read-only for you.
      </template>
    </div>

    <div v-if="!isLoading && household" class="space-y-6">
      <!-- Household Info -->
      <div class="household-info grid grid-cols-1 gap-4 rounded-lg border border-line bg-surface p-5 text-sm sm:grid-cols-2 sm:p-6" :class="isResident ? 'household-info--resident' : ''">
        <div class="household-info-item">
          <span class="household-info-label text-ink-muted">Contact Number</span>
          <p class="household-info-value min-w-0 break-all text-ink"><a :href="`tel:${household.contact_number}`" class="sa-tap-inline break-all underline-offset-4 transition-colors hover:text-navy hover:underline">{{ household.contact_number }}</a></p>
        </div>
        <div class="household-info-item">
          <span class="household-info-label text-ink-muted">Total Members</span>
          <p class="household-info-value tabular-nums text-ink">{{ household.total_members }}</p>
        </div>
        <div class="household-info-item household-info-address col-span-2" v-if="household.address">
          <span class="household-info-label text-ink-muted">Address</span>
          <p class="household-info-value break-words text-ink">{{ household.address }}</p>
        </div>
      </div>

      <!-- Assessment result: the vulnerability level is the answer; the model's
           confidence is supporting technical detail, not a risk percentage. -->
      <section v-if="!isResident" class="panel" aria-labelledby="vulnerability-result-title">
        <div class="flex flex-wrap items-start justify-between gap-5">
          <div class="min-w-0">
            <h2 id="vulnerability-result-title" class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">
              {{ VULNERABILITY_LEVEL_LABEL }}
            </h2>
            <p
              class="mt-1 text-3xl font-bold tracking-tight"
              :class="household.evacuation_priority ? priorityTextClass(household.evacuation_priority) : 'text-ink-faint'"
            >
              {{ vulnerabilityLabel(household.evacuation_priority) }}
            </p>
            <p v-if="latestIndicator" class="mt-1 text-xs text-ink-muted">
              Assessed {{ formatDate(latestIndicator.assessed_at) }}
            </p>
            <p class="mt-3 max-w-prose text-sm text-ink-secondary">
              This prototype screening result is not a validated evacuation recommendation. Confirm decisions
              with local disaster-response authorities and the household's current circumstances.
            </p>
          </div>

          <div class="shrink-0 rounded-lg border border-line bg-sunken px-4 py-3 text-right" :title="CONFIDENCE_TOOLTIP">
            <p class="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-faint">{{ CONFIDENCE_LABEL }}</p>
            <p class="mt-1 text-xl font-semibold tabular-nums text-ink-muted">{{ confidenceLabel(household.priority_score) }}</p>
            <p class="mt-1 text-[11px] text-ink-faint">Synthetic training leaf share</p>
          </div>
        </div>

        <p class="mt-4 text-xs leading-relaxed text-ink-muted">{{ CONFIDENCE_EXPLANATION }}</p>

        <div v-if="assessmentFactors.length" class="mt-4 border-t border-line pt-4">
          <h3 class="text-xs font-semibold uppercase tracking-[0.06em] text-ink-faint">Contributing factors</h3>
          <ul class="mt-2 flex flex-wrap gap-2">
            <li
              v-for="factor in assessmentFactors"
              :key="factor"
              class="rounded-full border border-line bg-sunken px-3 py-1 text-xs font-medium text-ink-secondary"
            >
              {{ factor }}
            </li>
          </ul>
          <p class="mt-2 text-[11px] text-ink-muted">
            These are the household characteristics the CART model reads when it assigns the vulnerability level.
          </p>
        </div>
        <p v-else class="mt-4 border-t border-line pt-4 text-xs text-ink-muted">
          No field assessment yet — the vulnerability level updates once the hazard and housing details are recorded below.
        </p>
      </section>

      <!-- Resident Account -->
      <div v-if="isSecretary" class="panel">
        <h2 class="panel-title mb-4">Resident Account</h2>

        <div v-if="household.resident_account" class="text-sm text-ink-secondary">
          Linked to <span class="font-medium">{{ household.resident_account.username }}</span>
          ({{ household.resident_account.status }})
        </div>

        <div v-else>
          <p class="text-ink-muted text-sm mb-4">
            No Resident account is linked yet. Residents don't self-register — create the account here,
            tied to this household.
          </p>
          <button
            v-if="!showResidentForm"
            @click="openResidentForm"
            class="link-action"
          >
            + Create Resident Account
          </button>

          <form v-else @submit.prevent="handleCreateResident" class="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 bg-sunken rounded-lg">
            <div class="sm:col-span-2">
              <span class="mb-1 block text-sm font-medium text-ink-secondary">Head of family</span>
              <p class="rounded-md border border-line bg-surface px-3.5 py-3 text-base font-medium text-ink-secondary">
                {{ household.head_of_family }}
              </p>
              <p class="mt-1.5 text-xs text-ink-muted">
                The resident account is always created for the head of the family. The name and email come from
                this household record, so they cannot be typed here.
              </p>
            </div>
            <div class="sm:col-span-2">
              <span class="mb-1 block text-sm font-medium text-ink-secondary">Email</span>
              <p class="rounded-md border border-line bg-surface px-3.5 py-3 text-base text-ink-secondary">
                {{ residentHeadEmail || 'No email recorded on the head of the family' }}
              </p>
            </div>
            <label class="col-span-2 text-sm text-ink-muted">
              <span class="mb-1 block font-medium text-ink-secondary">Deliver the generated credentials</span>
              <select v-model="residentForm.credential_delivery" class="form-input">
                <option value="email">Email them to the resident</option>
                <option value="screen">Show the password once on this screen</option>
              </select>
            </label>
            <p class="col-span-2 text-xs text-ink-muted">
              The username is generated from this household's number ({{ household.household_number }}).
              The resident will choose their own password the first time they sign in.
            </p>

            <p v-if="residentFormError" class="col-span-2 text-sm font-medium text-danger">{{ residentFormError }}</p>

            <div class="col-span-2 flex gap-3">
              <button type="submit" :disabled="isSavingResident" class="btn-primary">
                {{ isSavingResident ? 'Creating...' : 'Create Account' }}
              </button>
              <button type="button" @click="showResidentForm = false" class="btn-secondary">
                Cancel
              </button>
            </div>
          </form>
        </div>
      </div>

      <!-- Household Members -->
      <div class="panel">
        <div class="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <h2 class="panel-title">Household Members</h2>
            <span class="rounded-full border border-line bg-sunken px-2.5 py-1 text-xs font-semibold tabular-nums text-ink-muted">
              {{ activeMembers.length }}
            </span>
          </div>
          <button v-if="isSecretary" type="button" @click="toggleMemberForm" class="link-action">
            {{ showMemberForm ? 'Cancel' : '+ Add Member' }}
          </button>
        </div>

        <form
          v-if="showMemberForm"
          @submit.prevent="handleSaveMember"
          class="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4 p-4 bg-sunken rounded-lg"
        >
          <input v-model="memberForm.full_name" type="text" placeholder="Full Name" required class="form-input" />
          <input v-model="memberForm.email" type="email" placeholder="Email (required for the head)" class="form-input" />
          <input v-model="memberForm.contact_number" type="tel" inputmode="numeric" placeholder="Contact number" class="form-input" />
          <input v-model="memberForm.birth_date" type="date" required @change="handleBirthDateChange" class="form-input" />
          <input :value="memberForm.age ?? ''" type="number" readonly placeholder="Age" class="form-input is-readonly" />
          <select v-model="memberForm.sex" required class="form-input">
            <option value="" disabled>Sex</option>
            <option value="Male">Male</option>
            <option value="Female">Female</option>
          </select>
          <RelationshipSelect v-model="memberForm.relationship" required />
          <input v-model="memberForm.occupation" type="text" placeholder="Occupation (optional)" class="form-input" />
          <p class="sm:col-span-2 text-xs text-ink-muted">
            Health flags (senior citizen, PWD, pregnant, child) are recorded by the Barangay Healthworker
            in the health flags section below.
          </p>
          <div class="col-span-2 flex gap-3">
            <button type="submit" class="btn-primary">
              Add Member
            </button>
          </div>
        </form>

        <div v-if="isResident" class="household-members-wrap min-w-0 overflow-hidden rounded-lg border border-line">
          <div class="sa-table-scroll resident-members-scroll overflow-x-auto">
            <table class="resident-members-table w-full min-w-[900px] table-fixed border-collapse text-left text-sm">
              <colgroup>
                <col class="member-col-name w-[22%]" />
                <col class="member-col-age w-[8%]" />
                <col class="member-col-sex w-[9%]" />
                <col class="member-col-extra-col w-[23%]" />
                <col class="member-col-extra-col w-[18%]" />
                <col class="member-col-extra-col w-[20%]" />
              </colgroup>
              <thead class="bg-sunken">
                <tr class="border-b border-line text-xs font-semibold text-ink-secondary">
                  <th scope="col" class="member-head-name px-4 py-3">Name</th>
                  <th scope="col" class="member-head-age px-3 py-3 text-center">Age</th>
                  <th scope="col" class="member-head-sex px-3 py-3">Sex</th>
                  <th scope="col" class="member-col-extra px-4 py-3">Relationship to Head of Family</th>
                  <th scope="col" class="member-col-extra px-4 py-3">Birthdate</th>
                  <th scope="col" class="member-col-extra px-4 py-3">Occupation</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-line">
                <tr
                  v-for="member in activeMembers"
                  :key="member.member_id"
                  class="align-middle transition-colors hover:bg-sunken/60"
                >
                  <td class="member-cell-name px-4 py-3.5 font-medium text-ink">
                    <span class="member-name-text break-words">{{ member.full_name || '—' }}</span>
                    <span class="member-mobile-details">
                      <span class="sr-only">Relationship: </span>{{ member.relationship || '—' }}<span aria-hidden="true"> · </span><span class="sr-only">Birthdate: </span>{{ formatMemberBirthdate(member.birth_date) }}<span aria-hidden="true"> · </span><span class="sr-only">Occupation: </span>{{ member.occupation || '—' }}
                    </span>
                  </td>
                  <td class="member-cell-age px-3 py-3.5 text-center tabular-nums text-ink-secondary">{{ member.age ?? '—' }}</td>
                  <td class="member-cell-sex px-3 py-3.5 text-ink-secondary">{{ member.sex || '—' }}</td>
                  <td class="member-col-extra whitespace-normal break-words px-4 py-3.5 text-ink-secondary">
                    {{ member.relationship || '—' }}
                  </td>
                  <td class="member-col-extra whitespace-nowrap px-4 py-3.5 tabular-nums text-ink-secondary">
                    {{ formatMemberBirthdate(member.birth_date) }}
                  </td>
                  <td class="member-col-extra whitespace-normal break-words px-4 py-3.5 text-ink-secondary">
                    {{ member.occupation || '—' }}
                  </td>
                </tr>
                <tr v-if="activeMembers.length === 0">
                  <td colspan="6" class="px-4 py-8 text-center text-sm text-ink-muted">
                    No household members have been recorded yet.
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div v-else class="space-y-3">
          <article
            v-for="member in activeMembers"
            :key="member.member_id"
            class="overflow-hidden rounded-lg border border-line bg-surface transition-colors hover:border-line-strong"
          >
            <form
              v-if="editingMemberId === member.member_id"
              class="space-y-4 p-4 sm:p-5"
              :aria-label="`Edit ${member.full_name}`"
              @submit.prevent="handleSaveMember"
            >
              <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
                <div>
                  <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Editing member</p>
                  <h3 class="mt-1 text-base font-semibold text-ink">{{ member.full_name }}</h3>
                </div>
                <button type="button" @click="cancelMemberForm" class="link-action">Cancel</button>
              </div>

              <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label class="member-edit-field">
                  <span>Full name</span>
                  <input v-model="memberForm.full_name" type="text" required class="form-input" />
                </label>
                <label class="member-edit-field">
                  <span>Email</span>
                  <input v-model="memberForm.email" type="email" class="form-input" />
                </label>
                <label class="member-edit-field">
                  <span>Contact number</span>
                  <input v-model="memberForm.contact_number" type="tel" inputmode="numeric" class="form-input" />
                </label>
                <label class="member-edit-field">
                  <span>Birthdate</span>
                  <input v-model="memberForm.birth_date" type="date" required @change="handleBirthDateChange" class="form-input" />
                </label>
                <label class="member-edit-field">
                  <span>Age</span>
                  <input :value="memberForm.age ?? ''" type="number" readonly class="form-input is-readonly" />
                </label>
                <label class="member-edit-field">
                  <span>Sex</span>
                  <select v-model="memberForm.sex" required class="form-input">
                    <option value="" disabled>Select sex</option>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                  </select>
                </label>
                <div class="member-edit-field">
                  <span>Relationship</span>
                  <RelationshipSelect v-model="memberForm.relationship" required />
                </div>
                <label class="member-edit-field">
                  <span>Occupation <span class="font-normal normal-case tracking-normal text-ink-faint">(optional)</span></span>
                  <input v-model="memberForm.occupation" type="text" class="form-input" />
                </label>
              </div>

              <p class="text-xs text-ink-muted">
                Health flags are managed by the Barangay Healthworker in the section below.
              </p>
              <div class="flex flex-wrap gap-2 border-t border-line pt-3">
                <button type="submit" class="btn-primary">Save changes</button>
                <button type="button" @click="cancelMemberForm" class="btn-secondary">Cancel</button>
              </div>
            </form>

            <template v-else>
              <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line bg-sunken px-4 py-3.5 sm:px-5">
                <div class="min-w-0">
                  <div class="flex flex-wrap items-center gap-x-2 gap-y-1.5">
                    <h3 class="break-words text-sm font-semibold text-ink sm:text-base">{{ member.full_name }}</h3>
                    <span class="rounded-full border border-navy-line bg-navy-soft px-2.5 py-1 text-xs font-medium text-navy">
                      {{ member.relationship }}
                    </span>
                  </div>
                </div>
                <div v-if="isSecretary" class="flex shrink-0 items-center gap-1">
                  <button type="button" @click="startEditMember(member)" class="link-action">Edit</button>
                  <button type="button" @click="handleArchiveMember(member)" class="link-danger">Archive</button>
                </div>
              </div>

              <div class="space-y-4 px-4 py-4 sm:px-5">
                <dl class="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4">
                  <div class="min-w-0">
                    <dt class="member-label">Birthdate</dt>
                    <dd class="member-value tabular-nums">{{ member.birth_date || '—' }}</dd>
                  </div>
                  <div class="min-w-0">
                    <dt class="member-label">Age</dt>
                    <dd class="member-value tabular-nums">{{ member.age ?? '—' }}</dd>
                  </div>
                  <div class="min-w-0">
                    <dt class="member-label">Occupation</dt>
                    <dd class="member-value break-words">{{ member.occupation || '—' }}</dd>
                  </div>
                  <div class="min-w-0">
                    <dt class="member-label">Sex</dt>
                    <dd class="member-value">{{ member.sex || '—' }}</dd>
                  </div>
                </dl>

                <dl class="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div class="min-w-0 rounded-md border border-line bg-sunken px-3 py-2.5">
                    <dt class="member-label">Email</dt>
                    <dd class="mt-1 break-all text-sm leading-5 text-ink-secondary">{{ member.email || 'Not provided' }}</dd>
                  </div>
                  <div class="min-w-0 rounded-md border border-line bg-sunken px-3 py-2.5">
                    <dt class="member-label">Contact number</dt>
                    <dd class="mt-1 break-words text-sm leading-5 text-ink-secondary">{{ member.contact_number || 'Not provided' }}</dd>
                  </div>
                </dl>

                <div class="border-t border-line pt-3">
                  <p class="member-label">Health flags</p>
                  <ul v-if="memberFlags(member).length" class="mt-2 flex flex-wrap gap-1.5">
                    <li
                      v-for="flag in memberFlags(member)"
                      :key="flag"
                      class="rounded-full border border-ochre-line bg-ochre-soft px-2.5 py-1 text-xs font-medium text-ochre-strong"
                    >
                      {{ flag }}
                    </li>
                  </ul>
                  <p v-else class="mt-1 text-sm text-ink-faint">Not assessed</p>
                </div>
              </div>
            </template>
          </article>
        </div>
        <p v-if="!isResident && activeMembers.length === 0" class="text-ink-faint text-sm">No members recorded yet.</p>
      </div>

      <!-- Health Flags (Barangay Healthworker assessment) -->
      <div v-if="!isResident" class="panel">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="panel-title">Health flags</h2>
            <p class="mt-1 text-sm text-ink-muted">
              <template v-if="isResident">
                Recorded by your barangay health worker. These flags help responders know who may need
                extra help during an evacuation.
              </template>
              <template v-else>
                Recorded by the Barangay Healthworker. These flags feed the household's evacuation priority,
                and the Secretary cannot edit them.
              </template>
            </p>
          </div>
        </div>

        <div v-if="canEditHealthFields" class="mt-4 space-y-3">
          <p v-if="!activeMembers.length" class="rounded-lg bg-sunken p-4 text-sm text-ink-muted">
            No family members are recorded yet, so there are no flags to set.
          </p>
          <div
            v-for="member in activeMembers"
            :key="`flags-${member.member_id}`"
            class="rounded-lg border border-line p-3"
          >
            <p class="text-sm font-semibold text-ink">
              {{ member.full_name }}
              <span class="ml-1 text-xs font-normal text-ink-muted">({{ member.relationship }}, {{ member.age }} yrs)</span>
            </p>
            <div class="mt-2 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
              <label class="flex items-center gap-2">
                <input v-model="flagDraft[member.member_id].is_senior_citizen" type="checkbox" /> Senior citizen
              </label>
              <label class="flex items-center gap-2">
                <input v-model="flagDraft[member.member_id].is_pwd" type="checkbox" /> PWD
              </label>
              <label class="flex items-center gap-2">
                <input v-model="flagDraft[member.member_id].is_pregnant" type="checkbox" /> Pregnant
              </label>
              <label class="flex items-center gap-2">
                <input v-model="flagDraft[member.member_id].is_child" type="checkbox" /> Child
              </label>
            </div>
            <input
              v-model="flagDraft[member.member_id].other_flag"
              type="text"
              placeholder="Other flag (optional) — e.g. OFW, solo parent"
              class="form-input mt-2"
            />
          </div>
        </div>

        <!-- Footer of the panel: the save action sits below the member list so it
             never covers a member's flags while scrolling. -->
        <div
          v-if="canEditHealthFields"
          class="-mx-5 -mb-5 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-b-lg border-t border-line bg-sunken px-5 py-3.5 sm:-mx-6 sm:-mb-6 sm:px-6"
        >
          <p
            v-if="flagsMessage"
            class="text-sm font-medium"
            :class="flagsSuccess ? 'text-ok' : 'text-danger'"
            role="status"
          >
            {{ flagsMessage }}
          </p>
          <p v-else-if="hasUnsavedFlags" class="text-sm font-medium text-ochre-strong">
            Unsaved changes — press Save health flags to apply them.
          </p>
          <p v-else class="text-sm text-ink-muted">
            Tick the flags that apply to each member, then save.
          </p>
          <button type="button" :disabled="isSavingFlags" class="btn-primary" @click="saveHealthFlags">
            {{ isSavingFlags ? 'Saving...' : 'Save health flags' }}
          </button>
        </div>
        <p v-else class="mt-4 rounded-lg bg-sunken p-4 text-sm text-ink-muted">
          <template v-if="isHealthworker">
            This household is outside your assigned purok, so its health flags are read-only for you.
          </template>
          <template v-else>
            {{ activeMembers.length }} member(s) recorded. Flags are entered by the Barangay Healthworker.
          </template>
        </p>
      </div>

      <!-- Vulnerability Assessment -->
      <div v-if="!isResident" class="panel">
        <h2 class="panel-title mb-4">Vulnerability Assessment</h2>

        <!-- No assessment exists yet -->
        <div v-if="!latestIndicator">
          <p v-if="canCreateAssessment" class="text-ink-muted text-sm mb-4">
            No field assessment yet. Fill in the hazard and structural details below to create one.
          </p>
          <p v-else class="text-ink-faint text-sm">
            No field assessment yet. Waiting on a Barangay Kagawad/Tanod to complete the initial hazard and structural assessment.
          </p>

          <form v-if="canCreateAssessment" @submit.prevent="handleCreateAssessment" class="space-y-4">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label class="field-label">House Material</label>
                <select v-model="assessmentForm.house_material" required class="form-input">
                  <option value="" disabled>Select</option>
                  <option value="Concrete">Concrete</option>
                  <option value="Mixed">Mixed</option>
                  <option value="Light">Light</option>
                  <option value="Salvaged">Salvaged</option>
                </select>
              </div>
              <div>
                <label class="field-label">Roof Material</label>
                <select v-model="assessmentForm.roof_material" required class="form-input">
                  <option value="" disabled>Select</option>
                  <option value="Concrete">Concrete</option>
                  <option value="Mixed">Mixed</option>
                  <option value="GI Sheet">GI Sheet</option>
                  <option value="Cogon">Cogon</option>
                </select>
              </div>
            </div>

            <div>
              <label class="field-label">Hazard Types (select all that apply)</label>
              <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.flood_prone" /> Flood-prone</label>
                <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.storm_surge_prone" /> Storm surge-prone</label>
                <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.landslide_prone" /> Landslide-prone</label>
                <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.coastal_zone" /> Coastal zone</label>
              </div>
            </div>

            <div class="rounded-lg bg-sunken p-3">
              <p class="text-sm font-medium text-ink-secondary mb-2">Vulnerable members (from Household Members list)</p>
              <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm text-ink-muted">
                <span>Senior citizen: <strong>{{ memberDerivedFlags.has_senior_citizen ? 'Yes' : 'No' }}</strong></span>
                <span>PWD: <strong>{{ memberDerivedFlags.has_pwd ? 'Yes' : 'No' }}</strong></span>
                <span>Pregnant: <strong>{{ memberDerivedFlags.has_pregnant_member ? 'Yes' : 'No' }}</strong></span>
                <span>Child: <strong>{{ memberDerivedFlags.has_child ? 'Yes' : 'No' }}</strong></span>
              </div>
            </div>

            <button
              type="submit"
              :disabled="isSavingAssessment"
              class="btn-primary"
            >
              {{ isSavingAssessment ? 'Saving...' : 'Save Assessment' }}
            </button>
          </form>
        </div>

        <!-- Assessment exists — Secretary/Kagawad full edit -->
        <form v-else-if="canEditFullAssessment" @submit.prevent="handleUpdateAssessment" class="space-y-4">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="field-label">House Material</label>
              <select v-model="assessmentForm.house_material" required class="form-input">
                <option value="Concrete">Concrete</option>
                <option value="Mixed">Mixed</option>
                <option value="Light">Light</option>
                <option value="Salvaged">Salvaged</option>
              </select>
            </div>
            <div>
              <label class="field-label">Roof Material</label>
              <select v-model="assessmentForm.roof_material" required class="form-input">
                <option value="Concrete">Concrete</option>
                <option value="Mixed">Mixed</option>
                <option value="GI Sheet">GI Sheet</option>
                <option value="Cogon">Cogon</option>
              </select>
            </div>
          </div>

          <div>
            <label class="field-label">Hazard Zone (select all that apply)</label>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
              <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.flood_prone" /> Flood-prone</label>
              <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.storm_surge_prone" /> Storm surge-prone</label>
              <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.landslide_prone" /> Landslide-prone</label>
              <label class="flex items-center gap-2"><input type="checkbox" v-model="assessmentForm.coastal_zone" /> Coastal zone</label>
            </div>
            <p class="mt-2 text-xs text-ink-muted">
              Calculated Hazard Zone: <span class="font-semibold text-ink-secondary">{{ latestIndicator.hazard_zone }}</span>
              — derived automatically from the hazard types selected above, recalculated on save.
            </p>
          </div>

          <div class="rounded-lg bg-sunken p-3">
            <p class="text-sm font-medium text-ink-secondary mb-2">Vulnerable members (from Household Members list)</p>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm text-ink-muted">
              <span>Senior citizen: <strong>{{ memberDerivedFlags.has_senior_citizen ? 'Yes' : 'No' }}</strong></span>
              <span>PWD: <strong>{{ memberDerivedFlags.has_pwd ? 'Yes' : 'No' }}</strong></span>
              <span>Pregnant: <strong>{{ memberDerivedFlags.has_pregnant_member ? 'Yes' : 'No' }}</strong></span>
              <span>Child: <strong>{{ memberDerivedFlags.has_child ? 'Yes' : 'No' }}</strong></span>
            </div>
          </div>

          <button
            type="submit"
            :disabled="isSavingAssessment"
            class="btn-primary"
          >
            {{ isSavingAssessment ? 'Saving...' : 'Update Assessment' }}
          </button>
        </form>

        <!-- Assessment exists — BHW view (health fields are derived from Household Members, nothing left to edit here) -->
        <div v-else-if="canEditHealthFields" class="space-y-3">
          <p class="text-ink-muted text-sm">
            Health-related indicators are derived automatically from the Household Members list above.
            Structural and hazard details are managed by the Barangay Kagawad/Tanod.
          </p>
          <div class="rounded-lg bg-sunken p-3">
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm text-ink-muted">
              <span>Senior citizen: <strong>{{ memberDerivedFlags.has_senior_citizen ? 'Yes' : 'No' }}</strong></span>
              <span>PWD: <strong>{{ memberDerivedFlags.has_pwd ? 'Yes' : 'No' }}</strong></span>
              <span>Pregnant: <strong>{{ memberDerivedFlags.has_pregnant_member ? 'Yes' : 'No' }}</strong></span>
              <span>Child: <strong>{{ memberDerivedFlags.has_child ? 'Yes' : 'No' }}</strong></span>
            </div>
          </div>
        </div>

        <!-- Read-only (MDRRMO) -->
        <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm text-ink-secondary">
          <div>House Material: {{ latestIndicator.house_material }}</div>
          <div>Roof Material: {{ latestIndicator.roof_material }}</div>
          <div>Hazard Zone: {{ latestIndicator.hazard_zone }}</div>
          <div>Flood-prone: {{ latestIndicator.flood_prone ? 'Yes' : 'No' }}</div>
          <div>Storm surge-prone: {{ latestIndicator.storm_surge_prone ? 'Yes' : 'No' }}</div>
          <div>Landslide-prone: {{ latestIndicator.landslide_prone ? 'Yes' : 'No' }}</div>
          <div>Coastal zone: {{ latestIndicator.coastal_zone ? 'Yes' : 'No' }}</div>
          <div>Has senior citizen: {{ latestIndicator.has_senior_citizen ? 'Yes' : 'No' }}</div>
          <div>Has PWD: {{ latestIndicator.has_pwd ? 'Yes' : 'No' }}</div>
          <div>Has pregnant member: {{ latestIndicator.has_pregnant_member ? 'Yes' : 'No' }}</div>
          <div>Has child: {{ latestIndicator.has_child ? 'Yes' : 'No' }}</div>
        </div>

        <p v-if="assessmentMessage" :class="assessmentSuccess ? 'text-ok' : 'text-danger'" class="mt-3 text-sm font-medium">
          {{ assessmentMessage }}
        </p>
      </div>
    </div>

    <div v-else-if="isLoading" class="space-y-4" role="status">
      <span class="sr-only">Loading household…</span>
      <AppSkeleton height="1.75rem" width="16rem" />
      <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <AppSkeleton v-for="index in 4" :key="index" height="6rem" />
      </div>
    </div>

    <AppModal
      v-if="residentCredentials"
      title="Resident account created"
      description="Record these credentials now. The generated password will not be shown again, and the resident will be asked to choose a new one at first sign-in."
      title-id="resident-credentials-title"
      :closable="false"
      @close="closeResidentCredentials"
    >
      <dl class="overflow-hidden rounded-md border border-line text-sm">
        <div class="border-b border-line bg-sunken px-4 py-3">
          <dt class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Username</dt>
          <dd class="mt-1 font-mono text-base font-semibold text-ink">{{ residentCredentials.username }}</dd>
        </div>
        <div class="px-4 py-3">
          <dt class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Generated password</dt>
          <dd class="mt-1 break-all font-mono text-base font-semibold text-ink">{{ residentCredentials.password }}</dd>
        </div>
      </dl>
      <p v-if="credentialsCopyMessage" class="mt-3 text-sm font-medium text-ok" role="status">{{ credentialsCopyMessage }}</p>

      <template #footer>
        <AppButton variant="secondary" @click="copyResidentCredentials">Copy credentials</AppButton>
        <AppButton @click="closeResidentCredentials">I have recorded it</AppButton>
      </template>
    </AppModal>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as householdsApi from '@/services/householdsApi'
import * as authApi from '@/services/authApi'
import { calculateAge } from '@/services/age'
import { confirmAction } from '@/services/confirm'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import RelationshipSelect from '@/components/households/RelationshipSelect.vue'
import { isHeadRelationship } from '@/services/relationships'
import {
  CONFIDENCE_EXPLANATION,
  CONFIDENCE_LABEL,
  CONFIDENCE_TOOLTIP,
  VULNERABILITY_LEVEL_LABEL,
  confidenceLabel,
  vulnerabilityLabel,
} from '@/services/vulnerability'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const household = ref(null)
const isLoading = ref(true)
const showMemberForm = ref(false)
const editingMemberId = ref(null)
const isSavingAssessment = ref(false)
const assessmentMessage = ref('')
const assessmentSuccess = ref(false)
const showResidentForm = ref(false)
const isSavingResident = ref(false)
const residentFormError = ref('')
const residentCredentials = ref(null)
const credentialsCopyMessage = ref('')
const archiveError = ref('')

const memberForm = reactive({
  full_name: '',
  email: '',
  contact_number: '',
  birth_date: '',
  age: null,
  sex: '',
  relationship: '',
  occupation: '',
})

const residentForm = reactive({
  credential_delivery: 'screen',
})

const assessmentForm = reactive({
  house_material: '',
  roof_material: '',
  flood_prone: false,
  storm_surge_prone: false,
  landslide_prone: false,
  coastal_zone: false,
})

const role = computed(() => authStore.user?.role)
const isSecretary = computed(() => role.value === 'Barangay Secretary')
const isResident = computed(() => role.value === 'Resident')
const isHealthworker = computed(() => role.value === 'Barangay Healthworker')
const assignedPurok = computed(() => authStore.user?.assigned_purok || 'Not assigned')
const isHouseholdInAssignedPurok = computed(() => {
  const assigned = (authStore.user?.assigned_purok || '').trim().toLowerCase()
  const householdPurok = (household.value?.purok || '').trim().toLowerCase()
  return Boolean(assigned && householdPurok && assigned === householdPurok)
})
const canCreateAssessment = computed(() => ['Barangay Secretary', 'Barangay Kagawad/Tanod'].includes(role.value))
const canEditFullAssessment = computed(() => ['Barangay Secretary', 'Barangay Kagawad/Tanod'].includes(role.value))
const canEditHealthFields = computed(() => isHealthworker.value && isHouseholdInAssignedPurok.value)

const latestIndicator = computed(() => {
  if (!household.value || !household.value.vulnerability_indicators.length) return null
  return household.value.vulnerability_indicators[0]
})

const activeMembers = computed(() => (household.value?.members || []).filter((member) => !member.is_archived))

// The resident account belongs to the head of family — show their email rather
// than asking the Secretary to retype it.
const residentHeadEmail = computed(() => {
  const head = activeMembers.value.find((member) => isHeadRelationship(member.relationship))
  return (head?.email || '').trim()
})

// The characteristics the CART model actually reads (see
// backend/households/cart_classifier.py FEATURE_NAMES), written out in plain
// language so an officer can see WHY a household landed on its level instead of
// trusting the classification blindly.
const assessmentFactors = computed(() => {
  const indicator = latestIndicator.value
  if (!indicator) return []
  const factors = []
  if (indicator.has_senior_citizen) factors.push('Senior citizen in household')
  if (indicator.has_pwd) factors.push('Person with disability')
  if (indicator.has_pregnant_member) factors.push('Pregnant member')
  if (indicator.has_child) factors.push('Child under 18')
  if (indicator.house_material) factors.push(`House material: ${indicator.house_material}`)
  if (indicator.roof_material) factors.push(`Roof material: ${indicator.roof_material}`)
  if (indicator.hazard_zone) factors.push(`Hazard zone: ${indicator.hazard_zone}`)
  if (indicator.flood_prone) factors.push('Flood-prone area')
  if (indicator.storm_surge_prone) factors.push('Storm surge-prone area')
  if (indicator.landslide_prone) factors.push('Landslide-prone area')
  if (indicator.coastal_zone) factors.push('Coastal zone')
  return factors
})

function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' })
}

function formatMemberBirthdate(value) {
  if (!value) return '—'
  const [year, month, day] = value.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-PH', {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date)
}

const memberDerivedFlags = computed(() => ({
  has_senior_citizen: activeMembers.value.some((member) => member.is_senior_citizen),
  has_pwd: activeMembers.value.some((member) => member.is_pwd),
  has_pregnant_member: activeMembers.value.some((member) => member.is_pregnant),
  has_child: activeMembers.value.some((member) => member.is_child),
}))

// Health flags are the Barangay Healthworker's assessment. The draft holds
// their edits until "Save health flags" is pressed, so nothing changes by accident.
const flagDraft = reactive({})
const isSavingFlags = ref(false)
const flagsMessage = ref('')
const flagsSuccess = ref(false)

const FLAG_FIELDS = ['is_senior_citizen', 'is_pwd', 'is_pregnant', 'is_child']

// Lets the health worker see that something is waiting to be saved — the flags
// are not applied to the household (or the CART score) until they press Save.
const hasUnsavedFlags = computed(() => activeMembers.value.some((member) => {
  const draft = flagDraft[member.member_id]
  if (!draft) return false
  const flagsChanged = FLAG_FIELDS.some(
    (field) => Boolean(draft[field]) !== Boolean(member[field]),
  )
  return flagsChanged || (draft.other_flag || '') !== (member.other_flag || '')
}))

function memberFlags(member) {
  return [
    member.is_senior_citizen && 'Senior',
    member.is_pwd && 'PWD',
    member.is_pregnant && 'Pregnant',
    member.is_child && 'Child',
    member.other_flag,
  ].filter(Boolean)
}

function buildFlagDrafts() {
  for (const key of Object.keys(flagDraft)) delete flagDraft[key]
  for (const member of activeMembers.value) {
    flagDraft[member.member_id] = {
      is_senior_citizen: member.is_senior_citizen,
      is_pwd: member.is_pwd,
      is_pregnant: member.is_pregnant,
      is_child: member.is_child,
      other_flag: member.other_flag || '',
    }
  }
}

async function saveHealthFlags() {
  const confirmed = await confirmAction({
    title: 'Save health flags?',
    message: 'These health flags will update the household members and may change the household\'s vulnerability level.',
    confirmLabel: 'Save flags',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSavingFlags.value = true
  flagsMessage.value = ''
  try {
    for (const member of activeMembers.value) {
      const draft = flagDraft[member.member_id]
      const changes = {}
      for (const [field, value] of Object.entries(draft)) {
        const current = field === 'other_flag' ? (member.other_flag || '') : member[field]
        if (value !== current) changes[field] = value
      }
      if (Object.keys(changes).length) {
        await householdsApi.updateMember(route.params.id, member.member_id, changes)
      }
    }
    flagsSuccess.value = true
    flagsMessage.value = 'Health flags saved.'
    await loadHousehold()
  } catch (error) {
    flagsSuccess.value = false
    const data = error.response?.data
    flagsMessage.value = data
      ? Object.values(data).flat().join(' ')
      : 'Failed to save health flags.'
  } finally {
    isSavingFlags.value = false
  }
}

function handleBirthDateChange() {
  memberForm.age = calculateAge(memberForm.birth_date)
}

// Badge tone for the shared AppBadge component.
function priorityTone(priority) {
  if (priority === 'High') return 'danger'
  if (priority === 'Medium') return 'ochre'
  return 'ok'
}

// Colour for the vulnerability level text itself (the badge uses priorityTone).
function priorityTextClass(priority) {
  if (priority === 'High') return 'text-danger'
  if (priority === 'Medium') return 'text-ochre-strong'
  return 'text-ok'
}

async function loadHousehold() {
  isLoading.value = true
  const response = await householdsApi.getHousehold(route.params.id)
  household.value = response.data
  buildFlagDrafts()
  if (latestIndicator.value) {
    Object.assign(assessmentForm, latestIndicator.value)
  }
  isLoading.value = false
}

onMounted(async () => {
  if (isHealthworker.value) {
    try {
      await authStore.fetchProfile()
    } catch {
      // Keep the page usable; the banner falls back to "Not assigned".
    }
  }
  await loadHousehold()
})

function resetMemberForm() {
  Object.assign(memberForm, {
    full_name: '',
    email: '',
    contact_number: '',
    birth_date: '',
    age: null,
    sex: '',
    relationship: '',
    occupation: '',
  })
  editingMemberId.value = null
}

function toggleMemberForm() {
  if (showMemberForm.value) {
    showMemberForm.value = false
    resetMemberForm()
  } else {
    resetMemberForm()
    showMemberForm.value = true
  }
}

function startEditMember(member) {
  showMemberForm.value = false
  editingMemberId.value = member.member_id
  Object.assign(memberForm, {
    full_name: member.full_name,
    email: member.email || '',
    contact_number: member.contact_number || '',
    birth_date: member.birth_date || '',
    age: member.age,
    sex: member.sex,
    relationship: member.relationship,
    occupation: member.occupation || '',
  })
}

function cancelMemberForm() {
  showMemberForm.value = false
  resetMemberForm()
}

async function handleSaveMember() {
  const confirmed = await confirmAction({
    title: editingMemberId.value ? 'Save member changes?' : 'Add household member?',
    message: editingMemberId.value
      ? 'The household member record will be updated with these details.'
      : 'This person will be added to the household record.',
    confirmLabel: editingMemberId.value ? 'Save changes' : 'Add member',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  const { age, ...payload } = memberForm
  if (editingMemberId.value) {
    await householdsApi.updateMember(route.params.id, editingMemberId.value, payload)
  } else {
    await householdsApi.createMember(route.params.id, payload)
  }
  showMemberForm.value = false
  resetMemberForm()
  await loadHousehold()
}

async function handleArchiveMember(member) {
  const confirmed = await confirmAction({
    title: 'Archive household member?',
    message: `${member.full_name} will be removed from the active household and can be restored later by an administrator.`,
    confirmLabel: 'Archive member',
  })
  if (!confirmed) return
  await householdsApi.archiveMember(route.params.id, member.member_id)
  await loadHousehold()
}

async function handleArchive() {
  const confirmed = await confirmAction({
    title: 'Archive household?',
    message: 'This household will move to Archives and can be restored later by an administrator.',
    confirmLabel: 'Archive household',
  })
  if (!confirmed) return
  archiveError.value = ''
  try {
    await householdsApi.archiveHousehold(route.params.id)
    router.push({ name: 'households' })
  } catch (error) {
    const data = error.response?.data
    archiveError.value = data?.detail || (data ? Object.values(data).flat().join(' ') : 'Failed to archive household.')
  }
}

// The head's email is captured at registration; show it instead of asking the
// Secretary to retype it, and open the form without prefilling anything.
function openResidentForm() {
  showResidentForm.value = true
}

async function handleCreateResident() {
  const confirmed = await confirmAction({
    title: 'Create resident account?',
    message: 'A resident login will be created for this household. Make sure the household head details are correct before continuing.',
    confirmLabel: 'Create account',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSavingResident.value = true
  residentFormError.value = ''
  try {
    const response = await authApi.createResidentAccount({
      household_id: household.value.household_id,
      credential_delivery: residentForm.credential_delivery,
    })
    if (response.data.temporary_password) {
      residentCredentials.value = {
        username: response.data.username,
        password: response.data.temporary_password,
      }
      credentialsCopyMessage.value = ''
    }
    showResidentForm.value = false
    residentForm.credential_delivery = 'screen'
    await loadHousehold()
  } catch (error) {
    const data = error.response?.data
    residentFormError.value = data
      ? Object.values(data).flat().join(' ')
      : 'Failed to create Resident account.'
  } finally {
    isSavingResident.value = false
  }
}

async function copyResidentCredentials() {
  const credentials = `Username: ${residentCredentials.value.username}\nPassword: ${residentCredentials.value.password}`
  try {
    await navigator.clipboard.writeText(credentials)
    credentialsCopyMessage.value = 'Credentials copied. Store them securely.'
  } catch {
    credentialsCopyMessage.value = 'Copy is unavailable. Select and copy the credentials above.'
  }
}

function closeResidentCredentials() {
  residentCredentials.value = null
  credentialsCopyMessage.value = ''
}

async function handleCreateAssessment() {
  const confirmed = await confirmAction({
    title: 'Save vulnerability assessment?',
    message: 'This assessment will set the household\'s vulnerability level and evacuation priority.',
    confirmLabel: 'Save assessment',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSavingAssessment.value = true
  assessmentMessage.value = ''
  try {
    await householdsApi.createVulnerabilityIndicator(route.params.id, assessmentForm)
    assessmentSuccess.value = true
    assessmentMessage.value = 'Assessment saved.'
    await loadHousehold()
  } catch (error) {
    assessmentSuccess.value = false
    assessmentMessage.value = 'Failed to save assessment. Please check your input.'
  } finally {
    isSavingAssessment.value = false
  }
}

async function handleUpdateAssessment() {
  const confirmed = await confirmAction({
    title: 'Update vulnerability assessment?',
    message: 'This will replace the current assessment and may change the household\'s evacuation priority.',
    confirmLabel: 'Update assessment',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSavingAssessment.value = true
  assessmentMessage.value = ''
  try {
    await householdsApi.updateVulnerabilityIndicator(route.params.id, latestIndicator.value.indicator_id, assessmentForm)
    assessmentSuccess.value = true
    assessmentMessage.value = 'Assessment updated.'
    await loadHousehold()
  } catch (error) {
    assessmentSuccess.value = false
    assessmentMessage.value = 'Failed to update assessment.'
  } finally {
    isSavingAssessment.value = false
  }
}
</script>

<style scoped>
.member-mobile-details {
  display: none;
}

/*
 * Phone-sized viewports only. Tablets and desktops keep the six-column table
 * and the original household information card exactly as they are.
 */
@media (max-width: 767.98px), (orientation: landscape) and (max-height: 480px) {
  .household-info--resident {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: clamp(0.5rem, 1.8vw, 0.75rem) clamp(0.75rem, 3vw, 1rem);
    padding: clamp(0.75rem, 2.4vw, 1rem) clamp(0.875rem, 3vw, 1.25rem);
  }

  .household-info--resident .household-info-item {
    display: flex;
    min-width: 0;
    flex-direction: column;
    gap: 0.125rem;
  }

  .household-info--resident .household-info-address {
    grid-column: 1 / -1;
  }

  .household-info--resident .household-info-label {
    font-size: 0.75rem;
    line-height: 1.3;
  }

  .household-info--resident .household-info-value {
    font-size: 0.875rem;
    line-height: 1.35;
    overflow-wrap: anywhere;
  }

  .household-info--resident .household-info-value .sa-tap-inline {
    display: inline;
    min-width: 0;
    min-height: 0;
  }

  .resident-members-table {
    width: 100%;
    min-width: 0;
    table-layout: fixed;
    font-size: clamp(0.8125rem, 0.72rem + 0.4vw, 0.875rem);
  }

  .resident-members-table .member-col-name {
    width: 55%;
  }

  .resident-members-table .member-col-age {
    width: 20%;
  }

  .resident-members-table .member-col-sex {
    width: 25%;
  }

  .resident-members-table .member-col-extra-col {
    width: 0;
  }

  .resident-members-table .member-col-extra {
    display: none;
  }

  .resident-members-table th,
  .resident-members-table td {
    padding: clamp(0.5rem, 2.2vw, 0.75rem) clamp(0.375rem, 1.7vw, 0.75rem);
  }

  .member-name-text {
    display: block;
    overflow-wrap: anywhere;
  }

  .member-mobile-details {
    display: block;
    margin-top: 0.125rem;
    overflow-wrap: anywhere;
    color: var(--sa-ink-muted);
    font-size: 0.75rem;
    font-weight: 400;
    line-height: 1.35;
  }
}

.panel {
  @apply rounded-lg border border-line bg-surface p-5 sm:p-6;
}
.panel-title {
  @apply text-lg font-semibold tracking-tight text-ink;
}
.field-label {
  @apply mb-1.5 block text-sm font-semibold text-ink-secondary;
}
.member-label {
  @apply block text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-faint;
}
.member-value {
  @apply mt-1 text-sm leading-5 text-ink-secondary;
}
.member-edit-field {
  @apply block space-y-1.5 text-sm font-semibold text-ink-secondary;
}
.form-input {
  @apply h-12 w-full rounded-md border border-line-strong bg-surface px-3.5 text-base text-ink transition-colors placeholder:text-ink-faint focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)];
}
.form-input.is-readonly {
  @apply bg-sunken text-ink-secondary;
}
.btn-primary {
  @apply inline-flex min-h-tap items-center justify-center rounded-md bg-navy px-5 text-sm font-semibold text-ink-inverse shadow-card transition-colors hover:bg-navy-strong disabled:cursor-not-allowed disabled:opacity-55;
}
.btn-secondary {
  @apply inline-flex min-h-tap items-center justify-center rounded-md border border-line-strong bg-surface px-5 text-sm font-semibold text-ink transition-colors hover:bg-sunken;
}
.link-action {
  @apply inline-flex min-h-10 items-center rounded-sm px-1 text-sm font-semibold text-navy transition-colors hover:text-navy-strong;
}
.link-danger {
  @apply inline-flex min-h-10 items-center rounded-sm px-1 text-sm font-semibold text-danger transition-colors hover:underline;
}
</style>
