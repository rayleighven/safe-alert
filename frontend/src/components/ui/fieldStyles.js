/**
 * Shared form-control surface for the Civic Signal system.
 * Kept in one module so Input / Select / Textarea cannot drift apart.
 */

export const controlBase = [
  'w-full rounded-md border border-line-strong bg-surface px-3.5 text-base text-ink',
  'placeholder:text-ink-faint transition-colors duration-150',
  'focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)]',
  'disabled:cursor-not-allowed disabled:bg-sunken disabled:text-ink-muted',
  'read-only:bg-sunken read-only:text-ink-secondary',
  'aria-[invalid=true]:border-danger aria-[invalid=true]:focus:border-danger aria-[invalid=true]:focus:ring-[var(--sa-danger-line)]',
].join(' ')

export const labelBase = 'block text-sm font-semibold text-ink-secondary'

export const hintBase = 'mt-1.5 text-sm leading-snug text-ink-muted'

export const errorBase = 'mt-1.5 text-sm font-medium text-danger'
