export function accountLabel(saved?: string, provider?: string | null, email?: string | null) {
  const name = saved?.trim() || provider?.trim() || email?.split('@')[0] || 'Account'
  const parts = name.split(/\s+/)
  const initials = [parts[0], ...(parts.length > 1 ? [parts[parts.length - 1]] : [])]
    .map(part => Array.from(part)[0]).join('').toUpperCase()
  return {name, initials}
}

export const estimates = {
  income: 'Monthly income',
  savings: 'Liquid savings',
  essential: 'Monthly essentials',
  discretionary: 'Monthly discretionary expenses',
  debt: 'Monthly debt commitments',
  reserve: 'Emergency reserve target',
}

export type AmountKey = keyof typeof estimates
export type Profile = Record<AmountKey, string | null> & {
  display_name: string
  timezone: string
  theme: 'dark' | 'light'
  currency: 'INR'
  as_of: string | null
  completed: boolean
  revision: number
}

export const messages: Record<string, string> = {
  'auth/invalid-credential': 'Email or password is incorrect.',
  'auth/wrong-password': 'Email or password is incorrect.',
  'auth/user-not-found': 'Email or password is incorrect.',
  'auth/email-already-in-use': 'This email is already registered. Sign in or reset your password.',
  'auth/invalid-email': 'Enter a valid email address.',
  'auth/too-many-requests': 'Too many attempts. Please try again later.',
  'auth/account-exists-with-different-credential': 'Sign in with your existing method, then link Google in Account & Security.',
  'auth/credential-already-in-use': 'That Google account is linked to another user.',
  'auth/provider-already-linked': 'This provider is already linked.',
  'auth/requires-recent-login': 'Sign in again before linking a provider.',
  'auth/popup-closed-by-user': 'Google sign-in was cancelled.',
  'auth/popup-blocked': 'Allow pop-ups for this site and try again.',
  'auth/network-request-failed': 'Check your connection and try again.',
  'auth/invalid-action-code': 'This link is invalid or already used. Request a new one.',
  'auth/expired-action-code': 'This link expired. Request a new one.',
  'auth/weak-password': 'Choose a stronger password.',
  'auth/user-token-expired': 'Your session expired. Please sign in again.',
  'auth/user-disabled': 'Sign-in is unavailable for this account.',
}

export function message(error: unknown) {
  if (error instanceof PublicError) return error.message
  const code = (error as {code?: string})?.code
  return (code && messages[code]) || 'Could not complete that request. Please try again.'
}

export class PublicError extends Error {}

export function passwordValid(value: string) {
  return value.length >= 8 && value.length <= 128
}

export function amountValid(value: string) {
  return value === '' || /^\d{1,14}(\.\d{1,2})?$/.test(value)
}

export function formatAmount(value: string | null) {
  if (!value || !amountValid(value)) return 'Unknown'
  const [whole, fraction = ''] = value.split('.')
  return '₹' + BigInt(whole).toLocaleString('en-IN') + '.' + fraction.padEnd(2, '0')
}

export function matchesSave(expected: Profile, actual: Profile) {
  return actual.revision === expected.revision + 1 &&
    actual.completed === expected.completed &&
    actual.display_name === expected.display_name.trim() &&
    actual.as_of === expected.as_of && actual.timezone === expected.timezone &&
    actual.currency === expected.currency && actual.theme === expected.theme &&
    (Object.keys(estimates) as AmountKey[]).every(key => {
      const amount = actual[key]
      if (expected[key] === null) return amount === null
      return typeof amount === 'string' && amountValid(amount) &&
        formatAmount(amount) === formatAmount(expected[key])
    })
}

export function dateForZone(zone: string) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts()
  return ['year', 'month', 'day'].map(key => parts.find(p => p.type === key)?.value).join('-')
}
