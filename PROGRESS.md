# SAFE-ALERT Disaster Management & Situation Reports Progress

## Phase 0 — Baseline Verification & Decisions

### Verified Baseline Findings
- **PDF/Report generation (`backend/reports/views.py`, `backend/reports/pdf_utils.py`)**: No report or PDF computes situation report or disaster totals. Only `HouseholdReportView`, `EvacuationCenterReportView`, and `MyHouseholdReportView` exist. Situation report totals are computed only in `SituationReportViewSet.overview` (`backend/situation_reports/views.py`).
- **Per-barangay report history in frontend**: `frontend/src/services/situationReportsApi.js` defines `listSituationReports(params)`, but no Vue view/component calls it. `SituationReportsView.vue` only calls `getSituationReportOverview`.
- **Disaster status updates**: `DisasterDashboardView.vue` currently calls `evacuationCentersApi.updateDisaster(id, { status: 'Resolved' })` (`PATCH /api/disasters/{id}/`). `DisasterViewSet` (`backend/evacuation_centers/views.py`) allows `POST` (`MDRRMO`, `Secretary`, `Chairperson`, `Kagawad/Tanod`) and `PUT`/`PATCH` (`MDRRMO`, `Secretary`, `Chairperson`), with `has_object_permission` granting MDRRMO access to all disasters and Secretary/Chairperson access to their own barangay's disasters.

### Approved Decisions
1. **Resolve permissions**: MDRRMO Officer may resolve any disaster (barangay-scoped or municipality-wide). Barangay Secretary and BDRRMC Chairperson may resolve only their own barangay-scoped disasters. Barangay Kagawad/Tanod cannot resolve. Every resolve writes an audit log entry recording the actor's role.
2. **Reopen permissions**: MDRRMO Officer only, on all disasters (audit logged).
3. **Open `Checked-in` records on resolve**: Replace the hard block from commit `2c4c151` with confirm-with-warning. If open `Checked-in` records exist, return the open count and require `confirm_open_checkins=true` plus a non-empty `resolution_note`; record the override and open check-in count in the audit log. Update commit `2c4c151`'s behavior and tests accordingly.
4. **Progress tracking**: Tracked in `PROGRESS.md` at repository root and updated after each phase.
5. **Kagawad/Tanod declare**: Keep as is (may declare ongoing disasters for their own barangay).

## Phase 1 — Disaster Lifecycle, Permissions & Audit Log (Completed)

### Files Changed
- `backend/core/models.py` — Added `resolved_by`, `reopened_at`, `reopened_by`, and `resolution_note` to `Disaster`.
- `backend/core/migrations/0005_disaster_reopened_at_disaster_reopened_by_and_more.py` — Migration for the new `Disaster` lifecycle fields.
- `backend/evacuation_centers/permissions.py` — Updated `DisasterPermission` (`declare`/`create`: MDRRMO, Secretary, Chairperson, Kagawad/Tanod; `resolve`/`update`: MDRRMO on all disasters, Secretary & Chairperson on own barangay; `reopen`: MDRRMO only on all disasters; hard `DELETE` blocked).
- `backend/evacuation_centers/serializers.py` — Exposed `resolved_by`, `resolved_by_name`, `reopened_at`, `reopened_by`, `reopened_by_name`, and `resolution_note` as read-only on `DisasterSerializer`; rejected status changes on generic `PUT`/`PATCH` and non-`Ongoing` status on declare/create; added `DisasterResolveSerializer` (`resolution_note`, `confirm_open_checkins`).
- `backend/evacuation_centers/views.py` — Added dedicated `declare`, `resolve`, and `reopen` actions on `DisasterViewSet`, blocked `status`/`resolved_at` in generic `update`, implemented confirm-with-warning when open `Checked-in` records exist on resolve (`confirm_open_checkins=true` + non-empty `resolution_note`), cleared `resolved_at`/`resolved_by` and recorded `reopened_at`/`reopened_by` on reopen, and wrote `write_audit_log` entries for declare/resolve/reopen including actor role and override count.
- `backend/situation_reports/serializers.py` — Updated `SituationReportSerializer.validate_disaster` to reject `MDRRMO Officer`, require `user.barangay_id`, and allow only own-barangay or municipality-wide (`barangay=None`) disasters.
- `backend/evacuation_centers/tests.py` — Added `DisasterLifecycleRoleTests` and updated `test_resolve_with_open_checkins_requires_confirmation_and_note_then_audits_override` and `test_barangay_chair_can_resolve_own_disaster_and_mdrrmo_manages_global`.
- `backend/situation_reports/tests.py` — Added `SituationReportRolePermissionTests` covering barangay reporting roles, MDRRMO read-only enforcement, and BHW/Resident denial.
- `frontend/src/services/permissions.js` — Added `canReopenDisasters` (`MDRRMO Officer` only).
- `frontend/src/services/permissions.test.js` — Added unit tests for `canReopenDisasters`, `canViewSituationReports`, and `canSubmitSituationReports`.
- `frontend/src/services/evacuationCentersApi.js` — Added `declareDisaster`, `resolveDisaster`, and `reopenDisaster` API helpers.
- `frontend/src/views/incidents/DisasterDashboardView.vue` — Switched declare and resolve actions from generic `createDisaster`/`updateDisaster` calls to `declareDisaster` and `resolveDisaster` (Phase 4 adds the open check-ins confirmation/resolution-note dialog and MDRRMO Reopen UI).
- `frontend/src/views/incidents/DisasterDashboardView.test.js` — Updated API mocks for the new lifecycle endpoints.
- `frontend/src/views/evacuation-centers/EvacuationCenterDetailView.vue` — Switched inline disaster declaration call to `declareDisaster`.

### Verification
- `.\.venv\Scripts\python.exe manage.py check`: 0 issues.
- `.\.venv\Scripts\python.exe manage.py test situation_reports evacuation_centers --keepdb --noinput --verbosity=1`: 61 tests passed (`OK`). Note: other Django apps (`accounts`, `announcements`, `households`, `reports`, `core`) were not re-run in this command.
- `npm test` (Vitest): 16 files, 47 tests passed.
- `npm run build` (Vite): built cleanly.

## Phase 2 — Data Integrity, Carry-Forward Aggregation & Reporting Intervals (Completed)

### Files Changed
- `backend/core/models.py` — Added `report_interval_minutes` (`PositiveIntegerField(default=60)`) and check constraint `disasters_report_interval_valid` (`>= 1`) on `Disaster`.
- `backend/core/migrations/0006_disaster_report_interval_minutes_and_more.py` — Migration adding `report_interval_minutes` and constraint on `Disaster`.
- `backend/core/serializers.py` — Added `StrictWholeNumberField` rejecting booleans and decimal values (`3.0`, `3.5`, `'3.0'`, `'3.5'`) while allowing integers/null.
- `backend/evacuation_centers/serializers.py` — Exposed `report_interval_minutes` (`StrictWholeNumberField(required=False, min_value=1)`) on `DisasterSerializer`.
- `backend/situation_reports/models.py` — Added `as_of` (`DateTimeField(default=timezone.now)`) and nullable `correction_reason` (`TextField(null=True, blank=True)`); updated `Meta.ordering` to `['-as_of', '-submitted_at']` and replaced `sitrep_dsb_time_idx` with `sitrep_dsb_asof_idx`.
- `backend/situation_reports/migrations/0002_alter_situationreport_options_and_more.py` — Migration adding `as_of` (with `RunPython` backfill from `submitted_at` for existing rows), `correction_reason`, updated ordering, and `sitrep_dsb_asof_idx`.
- `backend/situation_reports/services.py` — Added single shared helper `summarize_disaster_situation` (and `resolve_confirmed_counts`, `get_previous_confirmed_casualties`) with docstrings documenting per-field last-confirmed carry-forward, `as_of`-based freshness/age against `disaster.report_interval_minutes`, and `null` vs `0` handling.
- `backend/situation_reports/serializers.py` — Enforced `StrictWholeNumberField(min_value=0)` on all 6 count fields, `as_of` not in the future (allowing pre-declaration timestamps), cross-field count rules (`people_evacuated <= people_affected`, `people_affected >= affected_households` strictly when both are non-null), `correction_reason` required only when `deceased` or `missing` decreases below the barangay's previous confirmed value, and freshness/age calculation from `as_of` + `disaster.report_interval_minutes`.
- `backend/situation_reports/views.py` — Updated `get_queryset()` ordering to `('-as_of', '-submitted_at', '-report_id')` and switched `overview()` to `summarize_disaster_situation` (returning `confirmed_counts` per barangay, carried-forward `totals`, and `freshness_limit_minutes` from `disaster.report_interval_minutes`). Note: Phase 0 verified no PDF/report endpoint computes situation report or disaster totals separately.
- `backend/situation_reports/tests.py` — Added `SituationReportDataIntegrityTests` (6 tests covering whole-number/non-negative counts, cross-field validation & `null` not treated as `0`, `as_of` future/pre-declaration & immutability, per-disaster `report_interval_minutes`, `correction_reason` decreases vs null/injured, and carry-forward cases for confirmed-then-null, confirmed-0-then-null, and all-null).
- `frontend/src/views/incidents/SituationReportsView.vue` — Added `Condition as of` (`as_of`) and `Correction reason` (`correction_reason`) form inputs, client validation for whole/non-negative counts, future `as_of`, and `correction_reason` when `deceased`/`missing` decreases, surfaced API field errors, and displayed both `as_of` and `submitted_at` (`Recorded ...`) plus `correction_reason` on barangay cards while preserving `'—'` for `null` vs `'0'` for confirmed zero.
- `frontend/src/views/incidents/DisasterDashboardView.vue` — Added `report_interval_minutes` input (default 60) to the disaster declaration modal.
- `frontend/src/views/incidents/SituationReportsView.test.js` — Added 2 Vitest component tests for both timestamps (`as_of` & `submitted_at`), `correction_reason` display and requirement on `deceased` decrease, and `'—'` vs `'0'` preservation.

### Verification
- `.\.venv\Scripts\python.exe manage.py check`: 0 issues.
- `.\.venv\Scripts\python.exe manage.py test situation_reports evacuation_centers --keepdb --noinput --verbosity=1`: 67 tests passed (`OK`). Note: other Django apps (`accounts`, `announcements`, `households`, `reports`, `core`) were not re-run in this command.
- `npm test` (Vitest): 17 files, 49 tests passed.
- `npm run build` (Vite): built cleanly.

## Phase 3 — Flagging, Consistency & Barangay History (Completed)

### Files Changed
- `backend/situation_reports/services.py` — Computed per-barangay flags strictly server-side inside `summarize_disaster_situation` (`ROAD_BLOCKED`, `URGENT_NEEDS`, `CASUALTIES` using confirmed values > 0 and never treating `null` as `0`, and `EVACUATION_MISMATCH`) alongside `evacuation_comparison` (`reported_evacuated` vs active `Checked-in` headcount excluding discharged/departed records, skipped when `people_evacuated` has never been confirmed).
- `backend/situation_reports/views.py` — Added `flags` and `evacuation_comparison` to each barangay row in `SituationReportViewSet.overview`, and added optional `?barangay=<uuid>` queryset filtering in `get_queryset()` for per-barangay history queries (newest-first).
- `backend/situation_reports/tests.py` — Added `SituationReportFlaggingAndHistoryTests` (3 tests covering `ROAD_BLOCKED`, `URGENT_NEEDS`, `CASUALTIES` with carried-forward & `null` safety, `EVACUATION_MISMATCH` excluding discharged/departed records and never blocking submission, and newest-first disaster/barangay filtering).
- `frontend/src/views/incidents/SituationReportsView.vue` — Displayed server-computed `flags` as colored `AppBadge` tags and `evacuation_comparison` warnings/counts; rendered carried-forward `confirmed_counts` per field with `as_of`-based age on barangay cards (`"Not confirmed"` for `null`, `"0"` for zero); sorted barangays for MDRRMO Officer (flagged -> overdue -> current -> awaiting first report) while keeping normal order for other roles; added default-on `"Not confirmed"` checkboxes per count field (disabled input + `null` payload when checked, `0` accepted when unchecked); showed `correction_reason` textarea only when `deceased` or `missing` decreases below the last confirmed value; and added an expandable per-barangay report history panel using `situationReportsApi.listSituationReports`.
- `frontend/src/views/incidents/SituationReportsView.test.js` — Updated and expanded component tests to 5 tests covering carried-forward counts/ages, `"Not confirmed"` display, server flags & evacuation comparison banner, `"Not confirmed"` toggles allowing `0`, conditional `correction_reason`, MDRRMO vs non-MDRRMO sorting, and per-barangay history loading.

### Verification
- `.\.venv\Scripts\python.exe manage.py check`: 0 issues.
- `.\.venv\Scripts\python.exe manage.py test situation_reports evacuation_centers --keepdb --noinput --verbosity=1`: 70 tests passed (`OK`). Note: other Django apps (`accounts`, `announcements`, `households`, `reports`, `core`) were not re-run in this command.
- `npm test` (Vitest): 17 files, 52 tests passed.
- `npm run build` (Vite): built cleanly.

## Phase 4 — Resolve Warnings, Reopen Reason, Impact Prefill & Finalization (Completed)

### Evacuation Transfer Verification
- Confirmed in `backend/evacuation_centers/models.py`, `backend/evacuation_centers/serializers.py`, and `frontend/src/views/evacuation-centers/EvacuationCenterDetailView.vue` that `EvacuationRecord` enforces at most one active `Checked-in` record per `(household, disaster)` via DB constraint `evac_rec_active_hh_dis_uniq` and serializer validation. Staff either mark the prior record `Departed` (setting `discharged_at`) before checking in at a new center, or `PATCH /api/evacuation-records/{id}/` moves the single active record's `center` atomically, so evacuees are never double-counted as `Checked-in`.

### Files Changed
- `backend/core/models.py` — Added nullable `finalized_by` (`ForeignKey` to `AUTH_USER_MODEL`) and `finalized_at` (`DateTimeField`) to `DisasterImpact`.
- `backend/core/migrations/0007_disasterimpact_finalized_at_and_more.py` — Migration adding `finalized_by` and `finalized_at` to `DisasterImpact`.
- `backend/evacuation_centers/serializers.py` — Exposed `impact_finalized_by_name` and `impact_finalized_at` on `DisasterSerializer`, added `confirm_urgent_needs` to `DisasterResolveSerializer`, added `DisasterReopenSerializer` (`reason`), and exposed read-only `finalized_by`, `finalized_by_name`, and `finalized_at` on `DisasterImpactSerializer`.
- `backend/evacuation_centers/views.py` — Updated `DisasterViewSet.resolve` to return `open_checkins_count` and `barangays_with_urgent_needs` when applicable, require `confirm_open_checkins=true` + non-empty `resolution_note` for open check-ins, require `confirm_urgent_needs=true` (without forcing a note) for urgent needs only, and log actor name, role, override, open check-in count, and urgent-needs barangays in `write_audit_log`. Updated `reopen` to record optional `reason` in `write_audit_log`. Added read-only `GET /api/disasters/{id}/impact-prefill/` (`impact_prefill`) backed by `summarize_disaster_situation` (never writes to `SituationReport` or `DisasterImpact`; preserves `null` vs `0`). Updated `impact` (`PUT`) to set `finalized_by`/`finalized_at` only on explicit save (preserving original finalization timestamp/actor on edits) and audit-log changed fields on subsequent edits.
- `backend/evacuation_centers/tests.py` — Updated `test_reopen_is_mdrrmo_only_clears_resolved_at_and_audits` and added 3 tests covering resolve with urgent needs only, resolve with both open check-ins & urgent needs, and `impact-prefill` + `finalized_by`/`finalized_at` + post-finalization edit audit logs.
- `frontend/src/services/evacuationCentersApi.js` — Updated `reopenDisaster(disasterId, data)` to accept payload and added `getDisasterImpactPrefill(disasterId)`.
- `frontend/src/views/incidents/DisasterDashboardView.vue` — Replaced simple resolve confirm with a modal displaying `open_checkins_count` and `barangays_with_urgent_needs` warnings, required checkboxes, and conditional `resolution_note` requirement; added MDRRMO-only `Reopen` button & reason modal on resolved disasters; added `"Impact pending"` badge and `"Finalized by X on date"` metadata; and prefilled unlogged impact forms from `getDisasterImpactPrefill` leaving `null` counts blank (`''`) and `0` as `0`.
- `frontend/src/views/incidents/DisasterDashboardView.test.js` — Expanded component tests to 5 tests covering `"Impact pending"`, finalization label, impact prefill & finalization on save, dual resolve warnings modal, and MDRRMO-only Reopen modal.

### Final Verification
- `.\.venv\Scripts\python.exe manage.py check`: 0 issues.
- `.\.venv\Scripts\python.exe manage.py test --keepdb --noinput --verbosity=1` (full backend suite): Ran 288 tests in 902.371s — 286 passed (including all `situation_reports` and `evacuation_centers` tests), 2 pre-existing failures in untouched `accounts.tests.ProfileNameValidationTests` (`test_a_real_name_is_accepted_and_trimmed` and `test_compound_names_with_single_separators_are_still_accepted`: `400 != 200`, `First name can only be changed by the Barangay Secretary.`).
- `npm test` (Vitest): 17 files, 54 passed (`54 passed (54)`).
- `npm run build` (`vite v8.4.2`): built cleanly in 5.50s.

## Auth Enhancement — "Remember me" Username & Area Sign-In Memory (Completed)

### Summary
Replaced the earlier longer-session "Remember me" implementation (which extended refresh/idle lifetimes) with a client-side sign-in convenience flow that remembers only `{ username, area }` in `localStorage` (`safe_alert_remembered`) while restoring the original 7-day refresh lifetime and 15-minute idle timeout for all sessions.

### Files Changed
- `backend/config/settings.py`, `backend/accounts/serializers.py`, `backend/accounts/tests.py` — Removed `REMEMBER_ME_REFRESH_TOKEN_LIFETIME`, `StrictBooleanField`, `remember_me`, and `RememberMeAuthTests`, restoring default 7-day refresh / 15-minute access lifetimes without `remember_me`.
- `frontend/src/services/sessionPolicy.js`, `frontend/src/services/authApi.js`, `frontend/src/stores/auth.js`, `frontend/src/composables/useSessionIdle.js` — Removed `REMEMBER_ME_IDLE_MINUTES`, `safe_alert_remember_me`, and `remember_me` API payload, restoring the 15-minute `SESSION_IDLE_TIMEOUT_MS` for all sessions.
- `frontend/src/services/rememberedSignIn.js` — Added shared area definitions (`SIGN_IN_AREAS`), safe `localStorage` read/write/clear helpers for `safe_alert_remembered` (`{ username, area }`), area validation/clearing for unknown/inactive areas, area-matching helper, and `getPostSignOutRoute()`.
- `frontend/src/views/auth/AccessSelectionView.vue` — Reused `SIGN_IN_AREAS` from `rememberedSignIn.js`.
- `frontend/src/components/AppNavBar.vue`, `frontend/src/components/dashboard/TopBar.vue`, `frontend/src/components/dashboard/ResidentShell.vue`, `frontend/src/views/auth/ForcePasswordChangeView.vue`, `frontend/src/main.js` — Redirected explicit logout and `SESSION_ENDED_EVENT` (idle/expired) via `getPostSignOutRoute()` to the remembered area's sign-in page when present, or `access-select` otherwise.
- `frontend/src/components/ui/AppInput.vue` — Exposed `focus()` so `LoginView.vue` can focus `#login-password` after prefilling or `#login-username` after `"Not you?"`.
- `frontend/src/views/auth/LoginView.vue` — Kept the unchecked-by-default `"Remember me"` checkbox with the note `"Remember my username and barangay on this device. Don't use on shared computers."`, prefilled username + checked box + focused password only for the matching remembered area, added `"Not you? Use a different account"` to clear the key/form without signing in, saved `{ username, area }` only on successful login when checked, deleted it on successful login when unchecked, and preserved `autocomplete="username"` / `autocomplete="current-password"`.
- `frontend/src/services/rememberedSignIn.test.js`, `frontend/src/views/auth/LoginView.test.js`, `frontend/src/services/sessionPolicy.test.js`, `frontend/src/stores/auth.test.js`, `frontend/src/composables/useSessionIdle.test.js` — Added tests for `rememberedSignIn` and `LoginView`, and restored original 15-minute idle / auth store tests.

### Verification
- `backend\.venv\Scripts\python.exe backend\manage.py check`: 0 issues.
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts.tests.LoginLockoutTests accounts.tests.SessionLifecycleTests --keepdb --noinput --verbosity=2`: 19 tests passed (`OK`). Note: other Django apps/test classes were not re-run in this command.
- `npm test` (Vitest): 18 files, 61 passed (`61 passed (61)`).
- `npm run build` (`vite v8.4.2`): built cleanly in 5.27s.
