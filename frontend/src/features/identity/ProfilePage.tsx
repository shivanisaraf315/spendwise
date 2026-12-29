import { useState, type FormEvent } from 'react'
import { linkWithPopup } from 'firebase/auth'
import { ArrowRight, Check, Save } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { google } from './firebase'
import { useSession } from './Session'
import { amountValid, dateForZone, estimates, formatAmount, message, type AmountKey, type Profile } from './model'

const zones = Array.from(new Set(['Asia/Kolkata', 'UTC', ...Intl.supportedValuesOf('timeZone')]))
const keys = Object.keys(estimates) as AmountKey[]

export function ProfilePage({onboarding = false}: {onboarding?: boolean}) {
  const {profile, user, update, dark} = useSession()
  const [draft,setDraft] = useState<Profile>(() => ({
    ...profile!, as_of: profile!.as_of || dateForZone(profile!.timezone),
  }))
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [success,setSuccess] = useState('')
  const [linked,setLinked] = useState(user?.providerData.some(p => p.providerId === 'google.com'))
  function change(values: Partial<Profile>) {
    setDraft(previous => ({...previous,...values}))
    setSuccess('')
    setError('')
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const finish = (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'finish'
    // Autofill can update the visible controls without firing React change events.
    const fields = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      const value: Profile = {
        ...draft, completed: draft.completed || finish, theme: dark ? 'dark' : 'light',
        display_name: String(fields.get('display_name')).trim(),
        timezone: String(fields.get('timezone')), as_of: String(fields.get('as_of')),
      }
      for (const key of keys) value[key] = String(fields.get(key) ?? '').trim() || null
      setDraft(value.completed && onboarding ? {...value,completed:false} : value)
      const saved = await update(value)
      setDraft(saved)
      if (!finish || !onboarding) setSuccess(onboarding ? 'Draft saved. You can return after signing in.' : 'Profile saved.')
    } catch (err) { setError(message(err)) }
    finally { setBusy(false) }
  }
  async function link() {
    if (!user) return
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await linkWithPopup(user,google())
      await user.getIdToken(true)
      setLinked(true)
      setSuccess('Google sign-in linked.')
    } catch (err) { setError(message(err)) }
    finally { setBusy(false) }
  }
  return <div className="max-w-4xl mx-auto">
    <p className="eyebrow mb-2">{onboarding ? 'Getting started' : 'Your workspace'}</p>
    <h1 className="font-bold tracking-tight text-3xl sm:text-4xl mb-3">{onboarding ? 'Set your starting point' : 'Your profile'}</h1>
    <p className="text-muted-foreground text-sm mb-6 break-words">{user?.email} · Verified</p>
    <form onSubmit={save}>
      <fieldset className="space-y-5" disabled={busy}>
        <Card className="grid sm:grid-cols-2 gap-5">
          <label className="field">Display name (optional)
            <Input name="display_name" maxLength={100} value={draft.display_name} autoComplete="nickname"
              onChange={e => change({display_name:e.target.value})}/>
          </label>
          <label className="field">Time zone
            <select name="timezone" className="bg-background rounded-lg border p-3 w-full font-normal" value={draft.timezone}
              onChange={e => change({timezone:e.target.value})}>
              {zones.map(zone => <option key={zone}>{zone}</option>)}
            </select>
          </label>
          <p className="text-sm sm:col-span-2">Currency · INR &nbsp; / &nbsp; Theme · {dark ? 'Dark' : 'Light'} (saved with profile)</p>
        </Card>
        <Card>
          <div className="flex flex-wrap justify-between items-center gap-4 mb-5">
            <div><h2 className="font-bold text-xl tracking-tight">Financial estimates</h2>
              <p className="text-sm mt-2">Leave unknown amounts blank. Enter 0 for none.</p></div>
            <label className="field">As of
              <Input name="as_of" type="date" required value={draft.as_of || ''} max={dateForZone(draft.timezone)}
                onChange={e => change({as_of:e.target.value})}/>
              <span className="text-xs font-normal">{draft.as_of?.split('-').reverse().join('/')}</span>
            </label>
          </div>
          <div className="grid sm:grid-cols-2 gap-5">
            {keys.map(key => <label key={key} className="field">{estimates[key]} (₹)
              <Input name={key} inputMode="decimal" placeholder="Unknown" value={draft[key] ?? ''}
                aria-invalid={!amountValid(draft[key] || '')}
                pattern="[0-9]{1,14}([.][0-9]{1,2})?" title="Enter a non-negative amount with up to two decimal places"
                onChange={e => change({[key]:e.target.value || null})}/>
              <span className="text-xs font-normal">{amountValid(draft[key] || '') ? formatAmount(draft[key]) : 'Use up to 14 digits and two decimal places.'}</span>
            </label>)}
          </div>
          <p className="mt-5 rounded-xl bg-secondary p-4 text-sm">No bank statement needed. You can update these estimates in your profile at any time.</p>
        </Card>
        {error && <p role="alert">{error}</p>}
        {success && <p role="status" className="flex items-center gap-2"><Check/>{success}</p>}
        <div className="flex gap-3 flex-wrap justify-end">
          {onboarding && <Button type="submit" value="draft" className="bg-card text-foreground border"><Save/> Save draft</Button>}
          <Button type="submit" value="finish">{busy ? 'Please wait…' : onboarding ? 'Continue to dashboard' : 'Save profile'} <ArrowRight/></Button>
        </div>
      </fieldset>
    </form>
    {!onboarding && <Card className="mt-6 flex flex-wrap gap-4 items-center justify-between">
      <h2 className="font-semibold">Sign-in methods</h2>
      {linked ? <span>Google linked</span> : <Button disabled={busy} onClick={link}>Link Google account</Button>}
    </Card>}
  </div>
}
