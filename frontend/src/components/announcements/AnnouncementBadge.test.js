import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AnnouncementBadge from './AnnouncementBadge.vue'

describe('AnnouncementBadge', () => {
  it('hides when count is 0 or negative', () => {
    expect(mount(AnnouncementBadge, { props: { count: 0 } }).find('span').exists()).toBe(false)
    expect(mount(AnnouncementBadge, { props: { count: -3 } }).find('span').exists()).toBe(false)
  })

  it('renders exact red circular count from 1 to 99', () => {
    const wrapper = mount(AnnouncementBadge, { props: { count: 7 } })
    const badge = wrapper.find('span')
    expect(badge.exists()).toBe(true)
    expect(badge.text()).toBe('7')
    expect(badge.classes()).toContain('bg-danger')
    expect(badge.classes()).toContain('text-white')
    expect(badge.classes()).toContain('rounded-full')
  })

  it('caps counts above 99 at 99+', () => {
    const wrapper = mount(AnnouncementBadge, { props: { count: 142 } })
    expect(wrapper.find('span').text()).toBe('99+')
  })
})
