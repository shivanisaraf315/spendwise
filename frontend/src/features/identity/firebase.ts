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

export function request(user: User, path: '/me/sync' | '/me' | '/auth/logout', data?: Profile) {
  return authenticated<Profile | undefined>(user,path,data ? 'PUT' : path === '/me' ? 'GET' : 'POST',data)
}

export async function authenticated<T>(user: User, path: string, method: 'GET'|'PUT'|'POST'|'DELETE', data?: unknown, signal?:AbortSignal) {
  const endpoint = new URL(config.api + path)
  if (endpoint.protocol !== 'https:' && !['localhost', '127.0.0.1'].includes(endpoint.hostname)) {
    throw new PublicError('A secure API connection is required.')
  }
  const token = await user.getIdToken()
  const report=path.startsWith('/reports/')
  const response = await fetch(endpoint, {
    headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
    cache: 'no-store', redirect: 'error', signal: signal ? AbortSignal.any([signal,AbortSignal.timeout(report?90000:20000)]) : AbortSignal.timeout(path.startsWith('/imports') ? 65000 : 20000),
    method, body: data ? JSON.stringify(data) : undefined,
  }).catch(() => {
    if(report)throw new PublicError('Report request interrupted. Try again or narrow the period.')
    if(path.startsWith('/assistant')) throw new PublicError('Assistant connection interrupted. Please try again.')
    throw new PublicError(data ? 'Could not confirm the save. Check your connection and retry.' :
      'Cannot reach the account service. Check your connection and retry.')
  })
  if (response.status === 401) {
    if (auth.currentUser === user) await signOut(auth)
    throw new PublicError('Your session expired. Please sign in again.')
  }
  if(report && !response.ok)throw new PublicError(response.status===409?'Records changed. Generate a fresh preview.':response.status===413?'Reports support 25,000 active transactions per user and 30,000 output rows. Reduce sections or dates for large outputs. Above the account limit, contact support. No records were exported.':response.status===429?'Reports are busy. Please try again shortly.':response.status===422?'Check the report dates, filters and section choices.':'Unable to generate a report. Please try again.')
  if(report && ['/reports/pdf','/reports/csv'].includes(path))return await response.blob() as T
  if(path.startsWith('/assistant') && !response.ok) throw new PublicError(response.status===409?'Conversation expired. Start a new conversation.':response.status===429?'Please wait a minute before asking again.':'Assistant unavailable. Please try again.')
  if (response.status === 403) throw new PublicError('Verify your email before continuing.')
  if(path.startsWith('/budgets')){
    if(response.status===409)throw new PublicError('Already recorded or changed. Refresh before trying again.')
    if(response.status===422)throw new PublicError('Check dates, account, category, positive amounts and threshold order.')
    if(response.status===404)throw new PublicError('This item is unavailable. Refresh to see current choices.')
  }
  if(path.startsWith('/stress')){
    if(response.status===422){
      const issue=await response.json().catch(()=>null)
      throw new PublicError(issue?.message || 'Check event amounts, dates, duration, income loss and any reimbursement. Include all tracked payments.')
    }
    if(response.status===404) throw new PublicError('This goal or scenario is unavailable. Refresh your selection.')
    if(response.status===409) throw new PublicError('This scenario already exists. Refresh your list.')
  }
  if(path.startsWith('/purchases')){
    if(response.status===422) throw new PublicError('Check price, financing terms, purchase date, horizon and mandatory debt.')
    if(response.status===404) throw new PublicError('This scenario, account or goal is no longer available. Refresh your choices.')
    if(response.status===409) throw new PublicError('Scenario already saved. Refresh your saved scenarios.')
  }
  if(path.startsWith('/planning')){
    if(response.status===409)throw new PublicError('Check available funds, duplicate payments and recent changes. Refresh before retrying.')
    if(response.status===422)throw new PublicError('Check amounts and dates. Pay up to the amount due or use prepayment before the due date.')
  }
  if (path.startsWith('/imports')) {
    if (response.status === 413) throw new PublicError('File too large. Use a CSV up to 10 MiB.')
    if (response.status === 422) throw new PublicError('Check the mapping, required headers and column counts. Use a UTF-8 CSV with 1–5,000 rows.')
    if (response.status === 409) throw new PublicError('Records changed. Refresh the preview before confirming.')
  }
  if (response.status === 409 && !path.startsWith('/me')) throw new PublicError('Conflict. Check for duplicate categories, linked refunds or newer changes. Refresh before retrying.')
  if (response.status === 409) throw new PublicError(data ?
    'A newer version exists. Refresh to review the saved values before editing again.' :
    'Account conflict. Sign in with your original provider.')
  if (response.status === 422) throw new PublicError('Check the date, amounts, time zone and name.')
  if (!response.ok) throw new PublicError('Account service unavailable. Try again shortly.')
  if (method !== 'GET' && (/^\/(accounts|categories|transactions|planning)/.test(path) || (path === '/imports' && (data as {confirm?:boolean})?.confirm))) window.dispatchEvent(new Event('ledger-changed'))
  if (path === '/imports/sample') return await response.blob() as T
  return (response.status === 204 ? undefined : await response.json()) as T
}
