const MESSAGE_CLASS = 'form-required-message'

function isBlank(value) {
  return value === null || value === undefined || (typeof value === 'string' && !value.trim())
}

function localIsoDate() {
  const today = new Date()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${today.getFullYear()}-${month}-${day}`
}

function messageFor(control) {
  if (isBlank(control.value)) return 'This field is required.'
  if (control.type === 'date' && control.value > localIsoDate()) {
    return 'This date cannot be in the future.'
  }
  if (!control.validity.valid) return control.validationMessage
  return ''
}

function setFieldState(control, showMessage = false) {
  if (!control.required || control.disabled || control.type === 'hidden') return true
  const message = messageFor(control)
  control.setCustomValidity(message)
  let help = control.parentElement?.querySelector(`:scope > .${MESSAGE_CLASS}[data-for="${control.id}"]`)
  if (!control.id) control.id = `required-${crypto.randomUUID()}`
  if (!help) {
    help = document.createElement('p')
    help.className = `${MESSAGE_CLASS} mt-1 text-xs text-red-600`
    help.dataset.for = control.id
    help.setAttribute('role', 'alert')
    control.insertAdjacentElement('afterend', help)
  }
  help.textContent = showMessage ? message : ''
  help.hidden = !showMessage || !message
  control.setAttribute('aria-invalid', String(Boolean(message)))
  return !message
}

function validateForm(form, showMessage = false) {
  if (form.dataset.skipRequiredValidation === 'true') return true
  const controls = [...form.querySelectorAll('input, select, textarea')]
  return controls.map((control) => setFieldState(control, showMessage)).every(Boolean)
}

export function installRequiredFieldValidation() {
  document.addEventListener('input', (event) => {
    const control = event.target
    if (!(control instanceof HTMLInputElement || control instanceof HTMLSelectElement || control instanceof HTMLTextAreaElement)) return
    if (control.form?.dataset.skipRequiredValidation === 'true') return
    setFieldState(control, control.form?.dataset.validationSubmitted === 'true')
  }, true)
  document.addEventListener('change', (event) => {
    const control = event.target
    if (control instanceof HTMLInputElement || control instanceof HTMLSelectElement || control instanceof HTMLTextAreaElement) {
      if (control.form?.dataset.skipRequiredValidation === 'true') return
      setFieldState(control, control.form?.dataset.validationSubmitted === 'true')
    }
  }, true)
  document.addEventListener('submit', (event) => {
    if (event.target.dataset.skipRequiredValidation === 'true') return
    event.target.dataset.validationSubmitted = 'true'
    if (!validateForm(event.target, true)) {
      event.preventDefault()
      event.stopImmediatePropagation()
    }
  }, true)
  // Forms are validated only when the user interacts with them. A global
  // MutationObserver used to rescan every form after each Vue DOM update,
  // which made dashboards increasingly sluggish as their content changed.
  document.addEventListener('focusin', (event) => {
    if (event.target.form) {
      event.target.form.noValidate = true
      validateForm(event.target.form, false)
    }
  }, true)
  document.addEventListener('click', (event) => {
    const submitter = event.target.closest?.('button[type="submit"], input[type="submit"]')
    const form = submitter?.form
    if (!form) return
    if (form.dataset.skipRequiredValidation === 'true') return
    form.noValidate = true
    form.dataset.validationSubmitted = 'true'
    if (!validateForm(form, true)) event.preventDefault()
  }, true)
}
