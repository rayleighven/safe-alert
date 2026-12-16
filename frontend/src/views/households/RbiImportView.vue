<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader title="Import RBI registry" description="Upload your barangay's Registry of Barangay Inhabitants workbook. The system reads households and residents from it, so you do not need to retype the records." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Household Records', to: { name: 'households' } }, { label: 'Import RBI' }]" />

    <AppAlert v-if="!isSecretary" tone="ochre">
      Only the Barangay Secretary can import an RBI registry.
    </AppAlert>

    <template v-else>
      <!-- Step 1: choose the workbook -->
      <AppCard>
        <h2 class="text-sm font-bold text-ink">1. Choose the RBI workbook</h2>
        <p class="mt-1 text-xs text-ink-muted">
          Excel (.xlsx) or a CSV exported from it. The official RBI Form A, one-row-per-resident sheets,
          and one-sheet-per-household workbooks are all supported.
        </p>

        <label
          class="mt-4 flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-line-strong bg-sunken/60 px-6 py-8 text-center transition-colors hover:border-navy-line hover:bg-navy-soft/40"
          :class="dragActive ? 'border-navy bg-navy-soft/60' : ''"
          @dragover.prevent="dragActive = true"
          @dragleave.prevent="dragActive = false"
          @drop.prevent="handleDrop"
        >
          <svg class="h-8 w-8 text-ink-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 16.5V4.5m0 0L7.5 9m4.5-4.5L16.5 9M4.5 19.5h15" />
          </svg>
          <span class="text-sm font-semibold text-ink-secondary">
            {{ selectedFile ? selectedFile.name : 'Drop the workbook here, or choose a file' }}
          </span>
          <span class="text-xs text-ink-muted">
            {{ selectedFile ? `${formatBytes(selectedFile.size)} selected` : 'PNG of a printed form will not work — upload the spreadsheet itself' }}
          </span>
          <input ref="fileInput" type="file" accept=".xlsx,.xlsm,.csv" class="sr-only" @change="handleFileChange" />
        </label>

        <div class="mt-4 flex flex-wrap items-center gap-3">
          <AppButton
            :disabled="!selectedFile || isAnalyzing"
            :loading="isAnalyzing"
            size="sm"
            @click="analyze"
          >
            {{ isAnalyzing ? 'Reading workbook…' : 'Read workbook' }}
          </AppButton>
          <AppButton
            v-if="selectedFile"
            variant="secondary"
            size="sm"
            @click="resetFile"
          >
            Clear
          </AppButton>
        </div>

        <AppAlert v-if="fileError" class="mt-3" tone="danger">{{ fileError }}</AppAlert>

        <details class="mt-5 rounded-xl bg-sunken p-4 text-xs text-ink-secondary">
          <summary class="cursor-pointer text-xs font-semibold text-ink-secondary">Which columns does the system read?</summary>
          <div class="mt-3 grid gap-4 sm:grid-cols-2">
            <div>
              <p class="font-semibold text-ink-secondary">Household</p>
              <p class="mt-1">Household No., Head of Family, Address, Purok/Sitio, Contact Number</p>
              <p class="mt-2 font-semibold text-ink-secondary">Recognised Filipino labels</p>
              <p class="mt-1">Numero ng Sambahayan, Punong Pamilya, Tirahan, Purok, Numero ng Telepono</p>
            </div>
            <div>
              <p class="font-semibold text-ink-secondary">Residents</p>
              <p class="mt-1">Last Name, First Name, Middle Name, Ext, Relationship to Head, Date of Birth, Age, Sex, Occupation, PWD, Pregnant, Remarks</p>
              <p class="mt-2 font-semibold text-ink-secondary">Recognised Filipino labels</p>
              <p class="mt-1">Apelyido, Pangalan, Gitnang Pangalan, Relasyon sa Punong Pamilya, Petsa ng Kapanganakan, Edad, Kasarian, Hanapbuhay</p>
            </div>
          </div>
          <p class="mt-3">
            Age is recalculated from the birth date when both are present. Senior citizen, child, PWD and
            pregnant flags are derived from age and from the remarks/occupation text. Titles, merged cells,
            blank spacer rows and signature footers are ignored.
          </p>
        </details>
      </AppCard>

      <!-- Step 2: review -->
      <AppCard v-if="analysis">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="text-sm font-bold text-ink">2. Review what will be imported</h2>
            <p class="mt-1 text-xs text-ink-muted">
              Nothing has been saved yet. Check the households below, then import.
            </p>
          </div>
          <span class="rounded-full bg-sunken px-3 py-1 text-xs font-semibold text-ink-secondary">
            {{ sheetLabel }}
          </span>
        </div>

        <dl class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div class="rounded-xl border border-line bg-sunken/70 p-3">
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">Households</dt>
            <dd class="mt-1 text-xl font-extrabold text-ink tabular-nums">{{ summary.households }}</dd>
          </div>
          <div class="rounded-xl border border-line bg-sunken/70 p-3">
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">Residents</dt>
            <dd class="mt-1 text-xl font-extrabold text-ink tabular-nums">{{ summary.members }}</dd>
          </div>
          <div class="rounded-xl border border-ok-line bg-ok-soft/70 p-3">
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-ok">Numbers generated</dt>
            <dd class="mt-1 text-xl font-extrabold text-ok tabular-nums">{{ summary.generated_numbers }}</dd>
          </div>
          <div class="rounded-xl border p-3" :class="summary.errors ? 'border-danger-line bg-danger-soft/70' : 'border-line bg-sunken/70'">
            <dt class="text-[11px] font-semibold uppercase tracking-wide" :class="summary.errors ? 'text-danger' : 'text-ink-muted'">Rows skipped</dt>
            <dd class="mt-1 text-xl font-extrabold tabular-nums" :class="summary.errors ? 'text-danger' : 'text-ink'">{{ summary.errors }}</dd>
          </div>
        </dl>

        <p v-if="summary.generated_numbers" class="mt-3 rounded-lg bg-ok-soft px-3 py-2 text-xs text-ok">
          {{ summary.generated_numbers }} household(s) had no household number in the sheet, so the system
          assigned one (for example {{ generatedExample }}).
        </p>

        <div v-if="errorIssues.length || warningIssues.length" class="mt-4 space-y-2">
          <div
            v-for="issue in visibleIssues"
            :key="`${issue.level}-${issue.row}-${issue.message}`"
            class="flex items-start gap-2 rounded-lg px-3 py-2 text-xs"
            :class="issue.level === 'error' ? 'bg-danger-soft text-danger' : 'bg-ochre-soft text-ochre-strong'"
          >
            <span class="mt-0.5 shrink-0 font-bold uppercase">{{ issue.level === 'error' ? 'Skipped' : 'Note' }}</span>
            <span>
              <span v-if="issue.sheet || issue.row" class="font-semibold">
                {{ issue.sheet }}<template v-if="issue.row"> row {{ issue.row }}</template>:
              </span>
              {{ issue.message }}
            </span>
          </div>
          <AppButton
            v-if="allIssues.length > visibleIssues.length"
            type="button"
            variant="ghost"
            size="sm"
            @click="showAllIssues = true"
          >
            Show all {{ allIssues.length }} messages
          </AppButton>
        </div>

        <div class="mt-5 overflow-hidden rounded-xl border border-line">
          <div class="sa-table-scroll overflow-x-auto">
            <table class="w-full min-w-[700px] text-left text-xs">
              <thead class="bg-sunken text-[11px] font-bold uppercase tracking-wide text-ink-muted">
                <tr>
                  <th class="px-4 py-2.5">Household #</th>
                  <th class="px-4 py-2.5">Head of family</th>
                  <th class="px-4 py-2.5">Purok</th>
                  <th class="px-4 py-2.5 text-center">Residents</th>
                  <th class="px-4 py-2.5">Members read</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-line">
                <tr v-for="household in analysis.households" :key="household.household_number" class="align-top">
                  <td class="px-4 py-3 font-mono text-[11px] font-semibold text-ink-secondary">
                    {{ household.household_number }}
                    <span v-if="household.number_generated" class="ml-1 rounded bg-ok-soft px-1.5 py-0.5 text-[10px] font-bold uppercase text-ok">new</span>
                  </td>
                  <td class="px-4 py-3 font-medium text-ink">{{ household.head_of_family }}</td>
                  <td class="px-4 py-3 text-ink-secondary">{{ household.purok }}</td>
                  <td class="px-4 py-3 text-center font-semibold text-ink tabular-nums">{{ household.member_count }}</td>
                  <td class="px-4 py-3 text-ink-secondary">
                    {{ household.members.map((member) => member.full_name).join(', ') }}
                    <span v-if="household.member_count > household.members.length">…</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <p v-if="summary.preview_truncated" class="mt-2 text-xs text-ink-muted">
          Only the first {{ analysis.households.length }} households are previewed; all
          {{ summary.households }} will be imported.
        </p>

        <div class="mt-5 flex flex-wrap items-center gap-3">
          <AppButton
            :disabled="isImporting"
            :loading="isImporting"
            size="sm"
            @click="commit"
          >
            {{ isImporting ? 'Importing…' : `Import ${summary.households} household(s), ${summary.members} resident(s)` }}
          </AppButton>
          <AppButton
            type="button"
            variant="secondary"
            size="sm"
            @click="resetFile"
          >
            Choose a different file
          </AppButton>
        </div>
        <AppAlert v-if="commitError" class="mt-3" tone="danger">{{ commitError }}</AppAlert>
      </AppCard>

      <!-- Step 3: done -->
      <AppCard v-if="result" class="border-ok-line bg-ok-soft/60">
        <div class="flex items-start gap-3">
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ok-soft text-lg text-ok" aria-hidden="true">✓</span>
          <div>
            <h2 class="text-sm font-bold text-ok">Import finished</h2>
            <p class="mt-1 text-xs text-ok">
              Created {{ result.created.households }} household(s) and {{ result.created.members }} resident(s)
              for {{ barangayName }}.
            </p>
            <p v-if="skippedCount" class="mt-1 text-xs text-ochre-strong">
              {{ skippedCount }} household(s) were skipped because their household number already exists.
            </p>
            <div class="mt-4 flex flex-wrap gap-3">
              <AppButton :to="{ name: 'households' }" size="sm">
                Open Household Records
              </AppButton>
              <AppButton
                type="button"
                variant="secondary"
                size="sm"
                @click="startAnother"
              >
                Import another workbook
              </AppButton>
            </div>
          </div>
        </div>
      </AppCard>
    </template>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import * as householdsApi from '@/services/householdsApi'
import { confirmAction } from '@/services/confirm'
import { useAuthStore } from '@/stores/auth'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppAlert from '@/components/ui/AppAlert.vue'

const MAX_ISSUES_SHOWN = 20

const authStore = useAuthStore()
const fileInput = ref(null)
const selectedFile = ref(null)
const dragActive = ref(false)
const isAnalyzing = ref(false)
const isImporting = ref(false)
const fileError = ref('')
const commitError = ref('')
const analysis = ref(null)
const result = ref(null)
const showAllIssues = ref(false)

const isSecretary = computed(() => authStore.user?.role === 'Barangay Secretary')
const barangayName = computed(() => authStore.user?.barangay_name || 'your barangay')
const summary = computed(() => analysis.value?.summary || {})
const sheetLabel = computed(() => (summary.value.sheets || []).join(', ') || 'Workbook')

const errorIssues = computed(() => (analysis.value?.issues || []).filter((issue) => issue.level === 'error'))
const warningIssues = computed(() => (analysis.value?.issues || []).filter((issue) => issue.level === 'warning'))
const allIssues = computed(() => [...errorIssues.value, ...warningIssues.value])
const visibleIssues = computed(() => (showAllIssues.value ? allIssues.value : allIssues.value.slice(0, MAX_ISSUES_SHOWN)))

const generatedExample = computed(() => {
  const generated = (analysis.value?.households || []).find((household) => household.number_generated)
  return generated?.household_number || 'RBI-POB-001'
})

const skippedCount = computed(() => warningIssues.value.filter((issue) => issue.message.includes('already exists')).length)

function formatBytes(bytes) {
  if (!bytes) return '0 KB'
  return bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`
}

function errorText(error) {
  const data = error.response?.data
  if (!data) return 'The workbook could not be read. Check that it is an .xlsx file and try again.'
  if (typeof data === 'string') return data
  return Object.values(data).flat().join(' ')
}

function selectFile(file) {
  if (!file) return
  if (!/\.(xlsx|xlsm|csv)$/i.test(file.name)) {
    fileError.value = 'Choose an .xlsx workbook (or a .csv file exported from it).'
    return
  }
  fileError.value = ''
  commitError.value = ''
  analysis.value = null
  result.value = null
  selectedFile.value = file
}

function handleFileChange(event) {
  selectFile(event.target.files?.[0])
}

function handleDrop(event) {
  dragActive.value = false
  selectFile(event.dataTransfer?.files?.[0])
}

async function analyze() {
  if (!selectedFile.value) return
  isAnalyzing.value = true
  fileError.value = ''
  commitError.value = ''
  analysis.value = null
  result.value = null
  showAllIssues.value = false
  try {
    const response = await householdsApi.analyzeRbiImport(selectedFile.value)
    analysis.value = response.data
  } catch (error) {
    fileError.value = errorText(error)
  } finally {
    isAnalyzing.value = false
  }
}

async function commit() {
  if (!selectedFile.value) return
  const confirmed = await confirmAction({
    title: 'Import this RBI file?',
    message: 'The validated households and members from this workbook will be added to the barangay records.',
    confirmLabel: 'Import households',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isImporting.value = true
  commitError.value = ''
  try {
    const response = await householdsApi.commitRbiImport(selectedFile.value)
    result.value = response.data
    analysis.value = null
  } catch (error) {
    commitError.value = errorText(error)
  } finally {
    isImporting.value = false
  }
}

function resetFile() {
  selectedFile.value = null
  analysis.value = null
  result.value = null
  fileError.value = ''
  commitError.value = ''
  showAllIssues.value = false
  // Let the same workbook be chosen again after clearing it.
  if (fileInput.value) fileInput.value.value = ''
}

function startAnother() {
  resetFile()
}
</script>
