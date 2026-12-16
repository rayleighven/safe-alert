import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AppTextarea from './AppTextarea.vue'

describe('AppTextarea', () => {
  it('connects its generated id to the label and hint', () => {
    const wrapper = mount(AppTextarea, { props: { label: 'Notes', hint: 'Optional details.' } })
    const textarea = wrapper.get('textarea')

    expect(wrapper.get('label').attributes('for')).toBe(textarea.attributes('id'))
    expect(textarea.attributes('aria-describedby')).toBe(wrapper.get('p').attributes('id'))
  })

  it('uses an explicit fieldId when provided', () => {
    const wrapper = mount(AppTextarea, { props: { label: 'Notes', fieldId: 'incident-notes' } })

    expect(wrapper.get('label').attributes('for')).toBe('incident-notes')
    expect(wrapper.get('textarea').attributes('id')).toBe('incident-notes')
  })
})
