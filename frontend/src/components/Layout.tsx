import { useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { useSession } from '@/features/identity/Session'
import { LogOut, UserRound } from 'lucide-react'
import {
  LayoutDashboard, ArrowLeftRight, Wallet, ChartPie, PiggyBank, Landmark,
  FlaskConical, ChartNoAxesCombined, Sparkles, Files, Settings, Menu, Moon,
  Sun, PanelLeftClose, PanelLeftOpen, X, TrendingUp, ChevronRight, LockKeyhole,
} from 'lucide-react'
import { Button } from './ui/button'

const future = [
  ['Transactions', ArrowLeftRight], ['Accounts', Wallet], ['Budgets', ChartPie],
  ['Savings & Goals', PiggyBank], ['Loans & EMI', Landmark],
  ['Financial Decision Lab', FlaskConical], ['Analytics', ChartNoAxesCombined],
  ['AI Assistant', Sparkles], ['Reports', Files], ['Settings', Settings],
] as const

function Brand() {
  return <div className="brand flex items-center gap-2 font-extrabold text-xl tracking-tight">
    <span className="grid size-9 place-items-center rounded-xl bg-primary text-primary-foreground"><TrendingUp /></span>
    <span className="label">SpendWise</span>
  </div>
}

function Sidebar({ action, close }: { action: ReactNode, close?: () => void }) {
  return <>
    <div className="flex items-center justify-between px-4 h-20 shrink-0"><Brand />{action}</div>
    <nav aria-label="Main" className="px-3 pb-4">
      <NavLink to="/dashboard" onClick={close} title="Dashboard" aria-label="Dashboard">
        <LayoutDashboard /><span className="label">Dashboard</span>
      </NavLink>
      <div className="label eyebrow mx-3 mt-7 mb-3">Coming soon</div>
      {future.map(([name, Icon]) =>
        <button key={name} disabled title={name + ' · Coming soon'} aria-label={name + ' unavailable'}>
          <Icon /><span className="label">{name}</span>
        </button>)}
    </nav>
    <div className="label mx-4 mt-auto mb-5 rounded-xl bg-secondary p-4 text-xs font-medium">
      <LockKeyhole className="mb-2" /> Financial features are unavailable in this build.
    </div>
  </>
}

export function Layout() {
  const [collapsed, setCollapsed] = useState(false)
  const { dark, toggle, profile, logout, user } = useSession()
  const page = useLocation().pathname.slice(1)
  const drawer = useRef<HTMLDialogElement>(null)
  const close = () => drawer.current?.close()
  return <div className={dark ? 'dark shell' : 'shell'}>
    <a className="sr-only focus:not-sr-only focus:absolute focus:z-10 bg-card" href="#main">Skip to content</a>
    <aside className={collapsed ? 'rail' : ''}>
      <Sidebar action={<Button variant="icon" className="toggle" aria-expanded={!collapsed}
        aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
        onClick={() => setCollapsed(!collapsed)}>
        {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
      </Button>} />
    </aside>
    <dialog ref={drawer} aria-label="Navigation" onClick={e => { if (e.target === drawer.current) close() }}>
      <div className="flex flex-col min-h-full">
        <Sidebar close={close} action={<Button variant="icon" aria-label="Close navigation" onClick={close}><X /></Button>} />
      </div>
    </dialog>
    <div className="min-w-0 flex-1">
      <header className="flex items-center gap-2 bg-card border-b px-4 md:px-8 h-17">
        <Button className="md:hidden" variant="icon" aria-label="Open navigation" onClick={() => drawer.current?.showModal()}><Menu /></Button>
        <div className="md:hidden"><Brand /></div>
        <div className="hidden md:flex gap-3 items-center text-sm font-semibold">
          <span className="text-muted-foreground font-normal">Workspace</span><ChevronRight size={15}/> <span className="capitalize">{page}</span>
        </div>
        <Button variant="icon" className="ml-auto border rounded-full" aria-label={dark ? 'Use light theme' : 'Use dark theme'}
          onClick={toggle}>
          {dark ? <Sun /> : <Moon />}
        </Button>
        {profile?.completed && <Link to="/profile" aria-label="Profile" className="flex items-center gap-2 rounded-xl p-2 bg-secondary"><UserRound/><span className="hidden sm:block text-sm">Profile</span></Link>}
        {user ? <Button variant="icon" aria-label="Sign out" onClick={logout}><LogOut/></Button> :
          <Link className="action" to="/login">Sign in</Link>}
      </header>
      <main id="main" className="mx-auto max-w-6xl p-5 md:p-8 xl:p-10"><Outlet /></main>
    </div>
  </div>
}
