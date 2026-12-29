import { useState } from 'react'
import { linkWithPopup, sendPasswordResetEmail } from 'firebase/auth'
import { Check, KeyRound, Link2, Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { useSession } from './Session'
import { auth, google } from './firebase'
import { message } from './model'

export function SecurityPage() {
  const {user} = useSession()
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [success,setSuccess] = useState('')
  if (!user) return null
  const providers = user.providerData.map(p => p.providerId)
  const googleLinked = providers.includes('google.com')
  const password = providers.includes('password')
  async function perform(action: 'link' | 'reset') {
    if (!user?.email || busy) return
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      if (action === 'link') {
        await linkWithPopup(user, google())
        await user.getIdToken(true)
        setSuccess('Google sign-in linked.')
      } else {
        await sendPasswordResetEmail(auth, user.email)
        setSuccess('Password reset email requested. Check your inbox and spam folder.')
      }
    } catch (err) { setError(message(err)) }
    finally { setBusy(false) }
  }
  return <div className="mx-auto max-w-3xl space-y-5">
    <p className="eyebrow">Your account</p>
    <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">Account &amp; Security</h1>
    <Card>
      <h2 className="text-xl font-bold tracking-tight">Sign-in methods</h2>
      <p className="text-sm text-muted-foreground mt-2 break-all">{user.email} · {user.emailVerified ? 'Verified' : 'Unverified'}</p>
      <div className="flex flex-wrap gap-4 items-center justify-between border-b py-6">
        <div className="flex items-center gap-3"><KeyRound aria-hidden="true"/> <div>
          <h3 className="font-semibold">Email and password</h3>
          <p className="text-sm text-muted-foreground">{password ? 'Connected' : 'Not connected'}</p>
        </div></div>
        {password && <Button disabled={busy} onClick={() => perform('reset')}>Send password reset email</Button>}
      </div>
      <div className="flex flex-wrap gap-4 items-center justify-between pt-6">
        <div className="flex items-center gap-3"><Link2 aria-hidden="true"/> <div>
          <h3 className="font-semibold">Google</h3>
          <p className="text-sm text-muted-foreground">{googleLinked ? 'Connected' : 'Not connected'}</p>
        </div></div>
        {!googleLinked && <Button disabled={busy} onClick={() => perform('link')}>Link Google account</Button>}
      </div>
      {busy && <p className="mt-5" role="status">Waiting for Firebase…</p>}
      {success && <p className="mt-5 rounded-lg bg-secondary p-3 text-sm" role="status">{success}</p>}
      {error && <p className="mt-5" role="alert">{error}</p>}
    </Card>
    <p className="text-sm text-muted-foreground">{password ?
      'Use the link in your email to choose a new password of 8–128 characters. Changing it may require signing in again.' :
      'Manage your Google password in your Google Account.'}</p>
  </div>
}

export function SettingsPage() {
  const {dark, toggle} = useSession()
  return <div className="mx-auto max-w-3xl space-y-5">
    <p className="eyebrow">Your account</p>
    <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">Settings</h1>
    <Card>
      <h2 className="text-xl font-bold">Appearance</h2>
      <p className="mt-2 text-sm text-muted-foreground">Change the theme for this session. Save your profile to make it your account preference.</p>
      <div className="mt-5 grid grid-cols-2 gap-3">
        {(['Light','Dark'] as const).map(label => {
          const active = dark === (label === 'Dark')
          const Icon = label === 'Dark' ? Moon : Sun
          return <Button key={label} aria-pressed={active} onClick={() => {if (!active) toggle()}}
            className={active ? '' : 'bg-background border text-foreground'}>
            <Icon aria-hidden="true"/>{label}{active && <Check aria-hidden="true"/>}
          </Button>
        })}
      </div>
    </Card>
    <Card className="bg-secondary">
      <h2 className="font-semibold">Coming in a later phase</h2>
      <p className="mt-2 text-sm">Notification preferences, privacy controls and account deletion are not available yet.</p>
    </Card>
  </div>
}
