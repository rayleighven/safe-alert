import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AppSelect from './AppSelect.vue'

describe('AppSelect', () => {
  it('connects its generated id to the label and error message', () => {
    const wrapper = mount(AppSelect, { props: { label: 'Barangay', error: 'Choose a barangay.' } })
    const select = wrapper.get('select')

    expect(wrapper.get('label').attributes('for')).toBe(select.attributes('id'))
    expect(select.attributes('aria-describedby')).toBe(wrapper.get('[role="alert"]').attributes('id'))
  })

  it('uses an explicit fieldId when provided', () => {
    const wrapper = mount(AppSelect, { props: { label: 'Barangay', fieldId: 'account-barangay' } })

    expect(wrapper.get('label').attributes('for')).toBe('account-barangay')
    expect(wrapper.get('select').attributes('id')).toBe('account-barangay')
  })
})
