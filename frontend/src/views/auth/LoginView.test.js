import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import LoginView from './LoginView.vue'

let mockQuery = {}

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useRoute: () => ({ query: mockQuery }),
    useRouter: () => ({ push: vi.fn() }),
    RouterLink: {
      props: ['to'],
      template: '<a :href="typeof to === \'string\' ? to : to?.name || \'#\'"><slot /></a>',
    },
  }
})

vi.mock('@/services/authApi', () => ({
  requestPasswordReset: vi.fn(),
  confirmPasswordReset: vi.fn(),
}))

const routerLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : to?.name || \'#\'"><slot /></a>',
}

describe('LoginView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockQuery = {}
    setActivePinia(createPinia())
  })

  it('displays the selected area and a Change area action button', () => {
    mockQuery = { access: 'Poblacion' }
    const wrapper = mount(LoginView, {
      global: { stubs: { 'router-link': routerLinkStub } },
    })

    expect(wrapper.text()).toContain('Signing in for')
    expect(wrapper.text()).toContain('Barangay Poblacion')

    const changeAreaControl = wrapper.find('a[href="access-select"]')
    expect(changeAreaControl.exists()).toBe(true)
    expect(changeAreaControl.text()).toContain('Change area')
    expect(changeAreaControl.classes()).toContain('sa-button')
  })

  it('displays Choose area when no access query is set', () => {
    const wrapper = mount(LoginView, {
      global: { stubs: { 'router-link': routerLinkStub } },
    })

    expect(wrapper.text()).toContain('Authorized community')
    const chooseAreaControl = wrapper.find('a[href="access-select"]')
    expect(chooseAreaControl.exists()).toBe(true)
    expect(chooseAreaControl.text()).toContain('Choose area')
  })
})
