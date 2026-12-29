import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { onIdTokenChanged, signOut, type User } from 'firebase/auth'
import { Navigate, Outlet } from 'react-router'
import { Button } from '@/components/ui/button'
import { auth, request } from './firebase'
import { matchesSave, message, PublicError, type Profile } from './model'

type Session = {
  user: User | null
  profile?: Profile
  loading: boolean
  failure?: string
}
const Context = createContext<(Session & {
  logout: () => Promise<void>
  update: (value: Profile) => Promise<Profile>
  dark: boolean
  toggle: () => void
  notice: string
}) | null>(null)

export function useSession() {
  const value = useContext(Context)
  if (!value) throw new Error('Missing session')
  return value
}

export function SessionProvider({children}: {children: ReactNode}) {
  const [state, setState] = useState<Session>({user: null, loading: true})
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark')
  const [notice, setNotice] = useState('')
  const sequence = useRef(0)
  const theme = (value: boolean) => {
    setDark(value)
    localStorage.setItem('theme', value ? 'dark' : 'light')
  }
  useEffect(() => onIdTokenChanged(auth, async user => {
    const ticket = ++sequence.current
    if (!user?.emailVerified) {
      setState({user, loading: false})
      return
    }
    setNotice('')
    setState(old => old.user?.uid === user.uid && old.profile ? old : {user, loading: true})
    try {
      const profile = await request(user, '/me/sync')
      if (sequence.current !== ticket || user !== auth.currentUser) return
      if (profile?.revision) theme(profile.theme === 'dark')
      setState({user, profile, loading: false})
    } catch (err) {
      if (sequence.current === ticket) setState({user, loading: false, failure: message(err)})
      if (!auth.currentUser) setNotice(message(err))
    }
  }), [])

  async function logout() {
    const current = auth.currentUser
    ++sequence.current
    setState({user: null, loading: true})
    setNotice('')
    try {
      if (current) await request(current, '/auth/logout')
    } catch {
      setNotice('Signed out locally. Server revocation could not be confirmed.')
    } finally {
      await signOut(auth)
      setState({user: null, loading: false})
    }
  }

  async function update(value: Profile) {
    const current = auth.currentUser
    if (!current || current !== state.user) throw new PublicError('Please sign in again.')
    let profile: Profile | undefined
    try {
      await request(current, '/me', value)
      profile = await request(current, '/me')
    } catch (err) {
      if (!auth.currentUser) setNotice(message(err))
      throw err
    }
    if (auth.currentUser !== current) throw new PublicError('Your session changed. Sign in again.')
    if (!profile || !matchesSave(value, profile)) {
      throw new PublicError('The saved profile did not match your changes. Refresh to review it.')
    }
    ++sequence.current
    theme(profile.theme === 'dark')
    setState({user: current, loading: false, profile})
    return profile
  }

  return <Context.Provider value={{...state, logout, update, dark, toggle: () => theme(!dark), notice}}>
    {children}
  </Context.Provider>
}

export function Gate({page}: {page: 'guest' | 'verify' | 'onboarding' | 'private' | 'account'}) {
  const {user, loading, profile, failure, logout} = useSession()
  if (loading) return <div className="shell items-center justify-center" role="status">Checking your session…</div>
  if (!user) return page === 'guest' ? <Outlet /> : <Navigate replace to="/login" />
  if (!user.emailVerified) return page === 'verify' ? <Outlet /> : <Navigate replace to="/verify" />
  if (failure || !profile) return <div className="shell flex-col gap-5 items-center justify-center">
    <p role="alert">{failure || 'Profile unavailable.'}</p>
    <Button onClick={() => location.reload()}>Retry</Button><Button onClick={logout}>Sign out</Button>
  </div>
  if (page === 'account') return <Outlet />
  if (!profile.completed) return page === 'onboarding' ? <Outlet /> : <Navigate replace to="/onboarding" />
  return page === 'private' ? <Outlet /> : <Navigate replace to="/dashboard" />
}
