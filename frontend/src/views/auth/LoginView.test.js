import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { REMEMBERED_SIGN_IN_KEY, saveRememberedSignIn } from '@/services/rememberedSignIn'
import LoginView from './LoginView.vue'

let mockQuery = {}
const mockPush = vi.fn()

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useRoute: () => ({ query: mockQuery }),
    useRouter: () => ({ push: mockPush }),
    RouterLink: {
      props: ['to'],
      template: '<a :href="typeof to === \'string\' ? to : to?.name || \'#\'"><slot /></a>',
    },
  }
})

vi.mock('@/services/authApi', () => ({
  login: vi.fn(),
  requestPasswordReset: vi.fn(),
  confirmPasswordReset: vi.fn(),
}))

import * as authApi from '@/services/authApi'

const routerLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : to?.name || \'#\'"><slot /></a>',
}

describe('LoginView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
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

  it('stores { username, area } only on successful login with Remember me checked and removes it when unchecked', async () => {
    mockQuery = { access: 'Poblacion' }
    authApi.login.mockResolvedValue({
      data: { access: 'acc', refresh: 'ref', user: { username: 'secretary', must_change_password: false } },
    })

    const wrapper = mount(LoginView, {
      global: { stubs: { 'router-link': routerLinkStub } },
    })

    const usernameInput = wrapper.find('#login-username')
    const passwordInput = wrapper.find('#login-password')
    const checkbox = wrapper.find('#login-remember-me')

    expect(usernameInput.attributes('autocomplete')).toBe('username')
    expect(passwordInput.attributes('autocomplete')).toBe('current-password')
    expect(checkbox.exists()).toBe(true)
    expect(checkbox.element.checked).toBe(false)
    expect(wrapper.text()).toContain("Remember my username and barangay on this device. Don't use on shared computers.")

    await usernameInput.setValue('secretary')
    await passwordInput.setValue('Correct-Horse-123!')
    await checkbox.setValue(true)
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(authApi.login).toHaveBeenLastCalledWith('secretary', 'Correct-Horse-123!', 'Poblacion')
    expect(JSON.parse(localStorage.getItem(REMEMBERED_SIGN_IN_KEY))).toEqual({
      username: 'secretary',
      area: 'poblacion',
    })

    await checkbox.setValue(false)
    await passwordInput.setValue('Correct-Horse-123!')
    await wrapper.find('form').trigger('submit.prevent')
    await flushPromises()

    expect(localStorage.getItem(REMEMBERED_SIGN_IN_KEY)).toBeNull()
  })

  it('prefills username, checks Remember me, leaves password empty, focuses password, and supports Not you?', async () => {
    saveRememberedSignIn('bhw_pob', 'Poblacion')
    mockQuery = { access: 'Poblacion' }

    const wrapper = mount(LoginView, {
      attachTo: document.body,
      global: { stubs: { 'router-link': routerLinkStub } },
    })
    await wrapper.vm.$nextTick()

    const usernameInput = wrapper.find('#login-username')
    const passwordInput = wrapper.find('#login-password')
    const checkbox = wrapper.find('#login-remember-me')

    expect(usernameInput.element.value).toBe('bhw_pob')
    expect(passwordInput.element.value).toBe('')
    expect(checkbox.element.checked).toBe(true)
    expect(document.activeElement).toBe(passwordInput.element)

    const notYouButton = wrapper.findAll('button').find((btn) => btn.text().includes('Not you? Use a different account'))
    expect(notYouButton).toBeTruthy()

    await notYouButton.trigger('click')
    await wrapper.vm.$nextTick()

    expect(localStorage.getItem(REMEMBERED_SIGN_IN_KEY)).toBeNull()
    expect(usernameInput.element.value).toBe('')
    expect(checkbox.element.checked).toBe(false)
    expect(authApi.login).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('does not prefill when opening a different area sign-in page', () => {
    saveRememberedSignIn('bhw_pob', 'Poblacion')
    mockQuery = { access: 'Cambanac' }

    const wrapper = mount(LoginView, {
      global: { stubs: { 'router-link': routerLinkStub } },
    })

    expect(wrapper.find('#login-username').element.value).toBe('')
    expect(wrapper.find('#login-remember-me').element.checked).toBe(false)
    expect(wrapper.text()).not.toContain('Not you? Use a different account')
    expect(JSON.parse(localStorage.getItem(REMEMBERED_SIGN_IN_KEY))).toEqual({
      username: 'bhw_pob',
      area: 'poblacion',
    })
  })
})
