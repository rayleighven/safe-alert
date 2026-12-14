import { onBeforeUnmount, ref, watch } from 'vue'
import api from '@/services/api'

export function resolveApiOrigin() {
  const apiUrl = import.meta.env.VITE_API_BASE_URL || window.location.origin
  try {
    return new URL(apiUrl, window.location.origin).origin
  } catch {
    return window.location.origin
  }
}

export function resolveMediaRequestUrl(src) {
  if (!src || typeof src !== 'string') return null
  if (src.startsWith('blob:') || src.startsWith('data:')) return null
  const apiOrigin = resolveApiOrigin()
  try {
    const parsed = new URL(src, apiOrigin)
    if (parsed.origin === apiOrigin && parsed.pathname.startsWith('/media/')) {
      return parsed.toString()
    }
  } catch {
    return null
  }
  return null
}

export function useAuthorizedMedia(getSrc, { onError } = {}) {
  const resolvedSrc = ref('')
  const loadFailed = ref(false)
  let currentObjectUrl = null
  let requestCounter = 0

  function revokeCurrent() {
    if (currentObjectUrl) {
      URL.revokeObjectURL(currentObjectUrl)
      currentObjectUrl = null
    }
  }

  async function load(src) {
    const token = ++requestCounter
    loadFailed.value = false
    revokeCurrent()

    if (!src) {
      resolvedSrc.value = ''
      return
    }

    const protectedUrl = resolveMediaRequestUrl(src)
    if (!protectedUrl) {
      resolvedSrc.value = src
      return
    }

    resolvedSrc.value = ''
    try {
      const response = await api.get(protectedUrl, { responseType: 'blob' })
      if (token !== requestCounter) return
      const objectUrl = URL.createObjectURL(response.data)
      currentObjectUrl = objectUrl
      resolvedSrc.value = objectUrl
    } catch {
      if (token !== requestCounter) return
      resolvedSrc.value = ''
      loadFailed.value = true
      onError?.()
    }
  }

  watch(getSrc, (nextSrc) => {
    load(nextSrc)
  }, { immediate: true })

  onBeforeUnmount(() => {
    requestCounter++
    revokeCurrent()
  })

  return { resolvedSrc, loadFailed }
}
