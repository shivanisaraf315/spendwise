import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Link } from 'react-router'
import { BadgeCheck, ChevronDown, LogOut, Settings, ShieldCheck, UserRound } from 'lucide-react'
import { useSession } from './Session'
import { accountLabel } from './model'

export function AccountMenu() {
  const {user, profile, logout} = useSession()
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const {name, initials} = accountLabel(profile?.display_name, user?.displayName, user?.email)
  const links = [
    [profile?.completed ? '/profile' : '/onboarding', 'My Profile', UserRound],
    ['/account/security', 'Account & Security', ShieldCheck],
    ['/settings', 'Settings', Settings],
  ] as const

  useEffect(() => {
    if (!open) return
    function outside(event: Event) {
      if (!root.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', outside)
    document.addEventListener('focusin', outside)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('focusin', outside)
    }
  }, [open])

  function navigateKeys(event: KeyboardEvent) {
    if (event.key === 'Escape' && open) {
      setOpen(false)
      trigger.current?.focus()
      return
    }
    if (!['ArrowDown','ArrowUp','Home','End'].includes(event.key)) return
    event.preventDefault()
    setOpen(true)
    const keyPressed = event.key
    requestAnimationFrame(() => {
      const items = Array.from(root.current?.querySelectorAll<HTMLElement>('.account-item') ?? [])
      const i = items.indexOf(document.activeElement as HTMLElement)
      const end = items.length - 1
      const index = keyPressed === 'Home' ? 0 : keyPressed === 'End' ? end :
        keyPressed === 'ArrowUp' ? (i <= 0 ? end : i - 1) : (i + 1) % items.length
      items[index]?.focus()
    })
  }

  function close() {
    setOpen(false)
    trigger.current?.focus()
  }

  if (!user) return null
  return <div className="relative" ref={root} onKeyDown={navigateKeys}>
    <button ref={trigger} type="button" aria-label={'Account menu for ' + name}
      aria-controls="account-options" aria-expanded={open} onClick={() => setOpen(!open)}
      className="flex items-center gap-1 rounded-full hover:bg-secondary focus-visible:ring-2">
      <span aria-hidden="true" className="grid size-10 place-items-center rounded-full bg-primary text-primary-foreground font-bold text-sm">{initials}</span>
      <ChevronDown aria-hidden="true" className="hidden sm:block"/>
    </button>
    <div hidden={!open} id="account-options" role="group" aria-label="Account options"
      className="absolute top-full right-0 z-30 mt-3 w-[min(20rem,calc(100vw_-_2rem))] max-h-[calc(100dvh_-_5rem)] overflow-auto rounded-2xl border bg-card shadow-xl p-2">
      <div className="px-3 py-4 border-b mb-1">
        <p className="font-semibold break-words">{name}</p>
        <p className="text-muted-foreground text-sm break-all">{user.email}</p>
        <span className="inline-flex items-center gap-1 text-xs font-semibold mt-3 bg-secondary px-2 py-1 rounded-lg">
          {user.emailVerified && <BadgeCheck aria-hidden="true"/>}
          {user.emailVerified ? 'Email verified' : 'Email not verified'}
        </span>
      </div>
      {links.map(([to,label,Icon]) =>
        <Link className="account-item" key={to} to={to} onClick={close}><Icon aria-hidden="true"/>{label}</Link>)}
      <div className="border-t mt-1 pt-1">
        <button type="button" className="account-item" onClick={() => {close(); void logout()}}>
          <LogOut aria-hidden="true"/>Sign out
        </button>
      </div>
    </div>
  </div>
}
