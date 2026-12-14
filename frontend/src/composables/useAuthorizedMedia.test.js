import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import { mount } from '@vue/test-utils'

vi.mock('@/services/api', () => ({
  default: {
    get: vi.fn(),
  },
}))

import api from '@/services/api'
import { resolveMediaRequestUrl, useAuthorizedMedia } from './useAuthorizedMedia'

describe('useAuthorizedMedia', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    globalThis.URL.createObjectURL = vi.fn(() => 'blob:mock-object-url')
    globalThis.URL.revokeObjectURL = vi.fn()
  })

  it('recognizes protected API /media/ URLs and skips external/blob URLs', () => {
    const apiBase = import.meta.env.VITE_API_BASE_URL || window.location.origin
    const apiOrigin = new URL(apiBase, window.location.origin).origin

    expect(resolveMediaRequestUrl(`${apiOrigin}/media/profile_avatars/me.png`)).toBe(
      `${apiOrigin}/media/profile_avatars/me.png`,
    )
    expect(resolveMediaRequestUrl('/media/evacuation_center_photos/hall.png')).toBe(
      `${apiOrigin}/media/evacuation_center_photos/hall.png`,
    )
    expect(resolveMediaRequestUrl('blob:http://localhost:5173/abc')).toBeNull()
    expect(resolveMediaRequestUrl('https://cdn.example.com/public.png')).toBeNull()
  })

  it('fetches protected media through api with Authorization interceptor and revokes on unmount', async () => {
    const blob = new Blob(['png'], { type: 'image/png' })
    api.get.mockResolvedValueOnce({ data: blob })

    const src = ref('/media/evacuation_center_photos/hall.png')
    const wrapper = mount({
      template: '<img v-if="resolvedSrc" :src="resolvedSrc" />',
      setup() {
        return useAuthorizedMedia(() => src.value)
      },
    })

    await vi.waitFor(() => {
      expect(api.get).toHaveBeenCalledTimes(1)
      expect(wrapper.find('img').attributes('src')).toBe('blob:mock-object-url')
    })

    expect(api.get.mock.calls[0][0]).toMatch(/\/media\/evacuation_center_photos\/hall\.png$/)
    expect(api.get.mock.calls[0][1]).toEqual({ responseType: 'blob' })

    wrapper.unmount()
    expect(globalThis.URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock-object-url')
  })
})
