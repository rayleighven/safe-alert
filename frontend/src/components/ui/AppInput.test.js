import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AppInput from './AppInput.vue'

describe('AppInput', () => {
  it('connects its generated id to the label and hint', () => {
    const wrapper = mount(AppInput, { props: { label: 'Email', hint: 'Use your work email.' } })
    const input = wrapper.get('input')

    expect(wrapper.get('label').attributes('for')).toBe(input.attributes('id'))
    expect(input.attributes('aria-describedby')).toBe(wrapper.get('p').attributes('id'))
  })

  it('uses an explicit fieldId when provided', () => {
    const wrapper = mount(AppInput, { props: { label: 'Email', fieldId: 'account-email' } })

    expect(wrapper.get('label').attributes('for')).toBe('account-email')
    expect(wrapper.get('input').attributes('id')).toBe('account-email')
  })
})
