import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ProfileView from './ProfileView.vue'
import ConfirmHost from '@/components/ConfirmHost.vue'
import * as authApi from '@/services/authApi'
import { ROLES } from '@/services/permissions'
import { useAuthStore } from '@/stores/auth'

const mockReplace = vi.fn()

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useRouter: () => ({ replace: mockReplace }),
    RouterLink: {
      props: ['to'],
      template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
    },
  }
})

vi.mock('@/services/authApi', () => ({
  updateProfile: vi.fn(),
  changePassword: vi.fn(),
}))

function mountWithConfirmHost(role) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const authStore = useAuthStore()
  authStore.user = {
    user_id: 'u1',
    username: 'user_test',
    role,
    status: 'Active',
  }
  authStore.fetchProfile = vi.fn().mockResolvedValue({
    user_id: 'u1',
    username: 'user_test',
    first_name: 'Maria',
    last_name: 'Santos',
    email: 'maria@example.com',
    contact_number: '+639171234567',
    role,
    status: 'Active',
    assigned_purok: 'Purok 1',
    avatar: '',
  })
  authStore.updateUser = vi.fn()
  authStore.clearSession = vi.fn()

  const host = mount(ConfirmHost, { global: { plugins: [pinia] }, attachTo: document.body })
  const view = mount(ProfileView, { global: { plugins: [pinia] }, attachTo: document.body })
  return { host, view }
}

describe('ProfileView', () => {
  let mounted = []

  beforeEach(() => {
    vi.clearAllMocks()
    document.body.innerHTML = ''
    authApi.updateProfile.mockResolvedValue({
      data: {
        username: 'user_test',
        first_name: 'Maria',
        last_name: 'Santos',
        email: 'maria@example.com',
        contact_number: '+639171234567',
        avatar: '',
      },
    })
  })

  afterEach(() => {
    mounted.forEach((w) => w.unmount())
    mounted = []
    document.body.innerHTML = ''
  })

  it.each(Object.values(ROLES))('prompts for confirmation before saving profile changes for %s', async (role) => {
    const { host, view } = mountWithConfirmHost(role)
    mounted.push(view, host)
    await flushPromises()

    await view.get('form').trigger('submit')
    await flushPromises()

    expect(document.body.textContent).toContain('Save profile changes?')
    expect(authApi.updateProfile).not.toHaveBeenCalled()

    const cancelBtn = [...document.body.querySelectorAll('button')]
      .find((btn) => btn.textContent.trim() === 'Cancel')
    cancelBtn.click()
    await flushPromises()

    expect(authApi.updateProfile).not.toHaveBeenCalled()
    expect(document.body.textContent).not.toContain('Save profile changes?')

    await view.get('form').trigger('submit')
    await flushPromises()

    const confirmBtn = [...document.body.querySelectorAll('button')]
      .filter((btn) => btn.textContent.trim() === 'Save changes')
      .pop()
    confirmBtn.click()
    await flushPromises()

    expect(authApi.updateProfile).toHaveBeenCalledOnce()
    expect(view.text()).toContain('Profile updated successfully.')
  })

  it('mentions the 30-day username cooldown when username is changed', async () => {
    const { host, view } = mountWithConfirmHost(ROLES.RESIDENT)
    mounted.push(view, host)
    await flushPromises()

    await view.get('#profile-username').setValue('resident_new')
    await view.get('form').trigger('submit')
    await flushPromises()

    expect(document.body.textContent).toContain('Save profile changes?')
    expect(document.body.textContent).toContain('once every 30 days')
  })
})
