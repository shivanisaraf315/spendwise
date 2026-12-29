import { initializeApp } from 'firebase/app'
import {
  initializeAuth, browserSessionPersistence, browserPopupRedirectResolver,
  GoogleAuthProvider, type User, signOut,
} from 'firebase/auth'
import { config } from '@/lib/config'
import { PublicError, type Profile } from './model'

export const auth = initializeAuth(initializeApp(config.firebase), {
  persistence: browserSessionPersistence,
  popupRedirectResolver: browserPopupRedirectResolver,
})

export function google() {
  const provider = new GoogleAuthProvider()
  provider.setCustomParameters({prompt: 'select_account'})
  return provider
}

export async function request(user: User, path: '/me/sync' | '/me' | '/auth/logout', data?: Profile) {
  const endpoint = new URL(config.api + path)
  if (endpoint.protocol !== 'https:' && !['localhost', '127.0.0.1'].includes(endpoint.hostname)) {
    throw new PublicError('A secure API connection is required.')
  }
  const token = await user.getIdToken()
  const response = await fetch(endpoint, {
    headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
    cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(20000),
    method: data ? 'PUT' : path === '/me' ? 'GET' : 'POST', body: data ? JSON.stringify(data) : undefined,
  }).catch(() => {
    throw new PublicError(data ? 'Could not confirm the save. Check your connection and retry.' :
      'Cannot reach the account service. Check your connection and retry.')
  })
  if (response.status === 401) {
    if (auth.currentUser === user) await signOut(auth)
    throw new PublicError('Your session expired. Please sign in again.')
  }
  if (response.status === 403) throw new PublicError('Verify your email before continuing.')
  if (response.status === 409) throw new PublicError(data ?
    'A newer version exists. Refresh to review the saved values before editing again.' :
    'Account conflict. Sign in with your original provider.')
  if (response.status === 422) throw new PublicError('Check the date, amounts, time zone and name.')
  if (!response.ok) throw new PublicError('Account service unavailable. Try again shortly.')
  if (path === '/auth/logout') return
  return await response.json() as Profile
}
