import { beforeEach, describe, expect, it } from 'vitest'
import {
  REMEMBERED_SIGN_IN_KEY,
  clearRememberedSignIn,
  getPostSignOutRoute,
  isRememberedAreaMatch,
  readRememberedSignIn,
  saveRememberedSignIn,
} from './rememberedSignIn'

describe('rememberedSignIn', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('stores only username and normalized area slug', () => {
    saveRememberedSignIn('  secretary_pob  ', 'Poblacion')
    expect(JSON.parse(localStorage.getItem(REMEMBERED_SIGN_IN_KEY))).toEqual({
      username: 'secretary_pob',
      area: 'poblacion',
    })

    saveRememberedSignIn('mdrrmo_chief', 'MDRRMO')
    expect(JSON.parse(localStorage.getItem(REMEMBERED_SIGN_IN_KEY))).toEqual({
      username: 'mdrrmo_chief',
      area: 'mdrrmo',
    })
  })

  it('clears invalid or unknown remembered areas and falls back to access-select', () => {
    localStorage.setItem(REMEMBERED_SIGN_IN_KEY, JSON.stringify({ username: 'user1', area: 'deleted-barangay' }))

    expect(readRememberedSignIn()).toBeNull()
    expect(localStorage.getItem(REMEMBERED_SIGN_IN_KEY)).toBeNull()
    expect(getPostSignOutRoute()).toEqual({ name: 'access-select' })
  })

  it('resolves post-sign-out route to the remembered area sign-in page', () => {
    saveRememberedSignIn('bhw_cambanac', 'Cambanac')
    expect(getPostSignOutRoute()).toEqual({ name: 'login', query: { access: 'Cambanac' } })

    saveRememberedSignIn('mdrrmo_officer', 'MDRRMO')
    expect(getPostSignOutRoute()).toEqual({ name: 'login', query: { access: 'MDRRMO' } })

    clearRememberedSignIn()
    expect(getPostSignOutRoute()).toEqual({ name: 'access-select' })
  })

  it('matches only the area the username was remembered for', () => {
    const remembered = saveRememberedSignIn('sec_pob', 'Poblacion')
    expect(isRememberedAreaMatch(remembered, 'Poblacion')).toBe(true)
    expect(isRememberedAreaMatch(remembered, 'Cambanac')).toBe(false)
    expect(isRememberedAreaMatch(remembered, 'MDRRMO')).toBe(false)
  })
})
