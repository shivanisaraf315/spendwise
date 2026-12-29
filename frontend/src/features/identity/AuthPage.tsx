import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { ArrowRight, Eye, EyeOff, Moon, Sun, TrendingUp, ShieldCheck } from 'lucide-react'
import {
  applyActionCode, confirmPasswordReset, createUserWithEmailAndPassword, reload,
  sendEmailVerification, sendPasswordResetEmail, signInWithEmailAndPassword,
  signInWithPopup,
} from 'firebase/auth'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useSession } from './Session'
import { auth, google } from './firebase'
import { message, passwordValid, PublicError } from './model'

export function Welcome({children}: {children: ReactNode}) {
  const {dark, toggle} = useSession()
  return <div className={dark ? 'shell dark' : 'shell'}>
    <div className="mx-auto grid w-full max-w-[1440px] p-4 sm:p-7 lg:grid-cols-[1fr_1.05fr]">
      <section className="hero relative overflow-hidden rounded-3xl flex flex-col p-6 sm:p-10 lg:p-14">
        <div className="flex items-center gap-3 text-xl font-bold tracking-tight">
          <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground"><TrendingUp /></span> SpendWise
          <Button variant="icon" className="ml-auto bg-white/10 hover:bg-white/20" onClick={toggle}
            aria-label={dark ? 'Use light theme' : 'Use dark theme'}>{dark ? <Sun/> : <Moon/>}</Button>
        </div>
        <div className="relative my-auto hidden lg:block pb-24">
          <p className="text-primary uppercase text-xs tracking-[.18em] font-bold mb-6">Your financial workspace</p>
          <p className="text-5xl xl:text-6xl tracking-tight font-semibold leading-[1.12]">Know where<br/>you stand.<br/><span className="text-primary">Plan what’s next.</span></p>
          <p className="text-white/80 max-w-sm mt-6 leading-7">Start with what you know. Save your estimates in rupees and refine them at your own pace.</p>
        </div>
        <svg aria-hidden="true" viewBox="0 0 560 250" preserveAspectRatio="none" className="absolute bottom-0 right-0 hidden lg:block h-1/3 w-full">
          {Array.from({length: 34}, (_, i) => <path key={i} fill="none" stroke="currentColor" opacity={.65-i*.014}
            d={`M-10 ${90+i*5} Q140 ${240+i*3} 300 ${118+i*4} T590 ${20+i*5}`}/>)}
        </svg>
        <Link to="/status" className="hidden lg:flex relative items-center gap-2 text-sm hover:underline"><ShieldCheck /> Service status</Link>
      </section>
      <main className="flex items-center justify-center px-2 py-8 sm:px-8">{children}</main>
    </div>
  </div>
}

const titles = {login: 'Welcome back', register: 'Create your account', verify: 'Check your inbox',
  forgot: 'Forgot your password?', reset: 'Choose a new password', confirm: 'Verify your email'}
type Mode = keyof typeof titles

export function AuthPage({mode}: {mode: Mode}) {
  const {user, logout, notice} = useSession()
  const navigate = useNavigate()
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [success,setSuccess] = useState('')
  const [visible,setVisible] = useState(false)
  const credentials = mode === 'login' || mode === 'register'
  const newPassword = mode === 'register' || mode === 'reset'
  const [code] = useState(() => new URLSearchParams(location.search).get('oobCode') || '')
  useEffect(() => {
    if (code) {
      const url = new URL(location.href)
      url.searchParams.delete('oobCode')
      url.searchParams.delete('apiKey')
      history.replaceState(history.state, '', url)
    }
  }, [code])
  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setSuccess('')
    try { await action() } catch (err) { setError(message(err)) }
    finally { setBusy(false) }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const email = String(fields.get('email') || '').trim().toLowerCase()
    const password = String(fields.get('password') || '')
    void run(async () => {
      if (newPassword && !passwordValid(password)) throw new PublicError('Use 8–128 characters.')
      if (mode === 'login') await signInWithEmailAndPassword(auth, email, password)
      if (mode === 'register') {
        const result = await createUserWithEmailAndPassword(auth, email, password)
        try { await sendEmailVerification(result.user) }
        catch { navigate('/verify?resend=1', {replace:true}) }
      }
      if (mode === 'verify' || mode === 'confirm') {
        if (mode === 'confirm') await applyActionCode(auth, code)
        if (auth.currentUser) {
          await reload(auth.currentUser)
          if (!auth.currentUser.emailVerified) throw new PublicError('Open the verification link first, then try again.')
          await auth.currentUser.getIdToken(true)
        }
        navigate('/login', {replace:true})
      }
      if (mode === 'forgot') {
        try { await sendPasswordResetEmail(auth, email) }
        catch (e) { if ((e as {code?:string}).code !== 'auth/user-not-found') throw e }
        setSuccess('If an account exists, a password reset link will arrive by email.')
      }
      if (mode === 'reset') {
        await confirmPasswordReset(auth, code, password)
        navigate('/login?reset=1', {replace:true})
      }
    })
  }
  return <Welcome>
    <div className="w-full max-w-[410px] space-y-5">
      <h1 className="font-bold tracking-tight text-3xl sm:text-4xl">{titles[mode]}</h1>
      {credentials && <p className="text-muted-foreground text-sm">{mode === 'login' ? 'Sign in to your SpendWise workspace.' : 'Verify your email to unlock your private profile.'}</p>}
      {mode === 'verify' && <p className="break-words">Open the link sent to {user?.email}. Return here to continue.</p>}
      {mode === 'forgot' && <p>Enter your account email to request a reset link.</p>}
      {location.search === '?resend=1' && <p role="alert">Email delivery failed. Try sending it again.</p>}
      {location.search === '?reset=1' && <p role="status">Password reset. Sign in again.</p>}
      {credentials && <>
        <Button disabled={busy} className="w-full border bg-card text-foreground hover:bg-secondary"
          onClick={() => run(async () => { await signInWithPopup(auth, google()) })}>
          <span aria-hidden="true" className="font-extrabold text-lg">G</span> Continue with Google
        </Button>
        <div className="flex items-center gap-4 text-muted-foreground text-xs"><hr className="flex-1"/>or use email<hr className="flex-1"/></div>
      </>}
      <form className="space-y-5" onSubmit={submit}>
        {(credentials || mode === 'forgot') && <label className="block text-sm font-semibold">Email address
          <Input className="mt-2 bg-card font-normal" name="email" type="email" autoComplete="email" required maxLength={254} />
        </label>}
        {(credentials || mode === 'reset') && <div>
          <label htmlFor="password" className="text-sm font-semibold">Password</label>
          <div className="relative mt-2">
            <Input id="password" name="password" className="pr-12 bg-card" type={visible ? 'text' : 'password'}
              autoComplete={newPassword ? 'new-password' : 'current-password'} required minLength={newPassword ? 8 : 1}
              maxLength={newPassword ? 128 : undefined} />
            <Button variant="icon" className="absolute right-1 top-1" aria-label={visible ? 'Hide password' : 'Show password'}
              onClick={() => setVisible(!visible)}>{visible ? <EyeOff/> : <Eye/>}</Button>
          </div>
          {newPassword && <small>Use 8–128 characters. No specific character types required.</small>}
        </div>}
        {mode === 'login' && <Link className="action block text-right" to="/forgot-password">Forgot password?</Link>}
        {(error || notice) && <p role="alert" className="text-sm font-medium">{error || notice}</p>}
        {success && <p role="status" className="bg-secondary rounded-xl p-3 text-sm">{success}</p>}
        <Button disabled={busy} type="submit" className="w-full py-3.5">{busy ? 'Please wait…' :
          ({login:'Sign in',register:'Create account',verify:'I’ve verified my email',forgot:'Send reset link',reset:'Reset password',confirm:'Confirm email'})[mode]} <ArrowRight/></Button>
      </form>
      {mode === 'verify' ? <div className="flex justify-between">
        <button className="action" disabled={busy} onClick={() => run(async () => {
          if (user) await sendEmailVerification(user)
          setSuccess('Verification email sent.')
        })}>Resend email</button>
        <button onClick={logout} className="action">Sign out</button>
      </div> : <p className="text-center text-sm">
        {mode === 'login' ? <>New to SpendWise? <Link className="action" to="/register">Create an account</Link></>
          : <Link className="action" to="/login">Back to sign in</Link>}
      </p>}
      <Link className="lg:hidden block text-center action" to="/status">Service status</Link>
    </div>
  </Welcome>
}
