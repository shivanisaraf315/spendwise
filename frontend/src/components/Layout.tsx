import { useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { useSession } from '@/features/identity/Session'
import { lazy, Suspense } from 'react'
import { AccountMenu } from '@/features/identity/AccountMenu'
import {
  LayoutDashboard, ArrowLeftRight, Wallet, ChartPie, PiggyBank, Landmark,
  FlaskConical, ChartNoAxesCombined, Sparkles, Files, Menu, Moon,
  Sun, PanelLeftClose, PanelLeftOpen, X, TrendingUp, ChevronRight,
} from 'lucide-react'
import { Button } from './ui/button'

const Centre = lazy(() => import('@/features/budgets/Centre').then(m => ({default:m.Centre})))

const available = [
  ['Budgets', ChartPie],
  ['Transactions', ArrowLeftRight], ['Accounts', Wallet], ['Analytics', ChartNoAxesCombined], ['AI Assistant', Sparkles],
  ['Savings & Goals', PiggyBank], ['Loans & EMI', Landmark], ['Financial Decision Lab', FlaskConical],
] as const
const future = [
  ['Reports', Files],
] as const

function Brand() {
  return <div className="brand flex items-center gap-2 font-extrabold text-xl tracking-tight">
    <span className="grid size-9 place-items-center rounded-xl bg-primary text-primary-foreground"><TrendingUp /></span>
    <span className="label">SpendWise</span>
  </div>
}

function Sidebar({ action, close }: { action: ReactNode, close?: () => void }) {
  const {profile} = useSession()
  return <>
    <div className="flex items-center justify-between px-4 h-20 shrink-0"><Brand />{action}</div>
    <nav aria-label="Main" className="px-3 pb-4">
      <NavLink to="/dashboard" onClick={close} title="Dashboard" aria-label="Dashboard">
        <LayoutDashboard /><span className="label">Dashboard</span>
      </NavLink>
      {profile?.completed && available.map(([name,Icon]) =>
        <NavLink key={name} to={name==='AI Assistant'?'/assistant':name==='Financial Decision Lab'?'/decision-lab':name==='Savings & Goals'?'/savings':name==='Loans & EMI'?'/loans':'/'+name.toLowerCase()} onClick={close} title={name} aria-label={name}>
          <Icon/><span className="label">{name}</span>
        </NavLink>)}
      <div className="label eyebrow mx-3 mt-7 mb-3">Coming soon</div>
      {(profile?.completed ? future : [...available,...future]).map(([name, Icon]) =>
        <button key={name} disabled title={name + ' · Coming soon'} aria-label={name + ' unavailable'}>
          <Icon /><span className="label">{name}</span>
        </button>)}
    </nav>
    {profile?.completed && <Link className="label mx-6 mt-auto mb-5 action" to="/status" onClick={close}>Service status</Link>}
  </>
}

export function Layout() {
  const [tip,showTip]=useState<{text:string;top:number;left:number}>()
  function hint(e:React.SyntheticEvent<HTMLElement>){
    const target=(e.target as Element).closest('nav [aria-label]')
    const rect=e.currentTarget.getBoundingClientRect()
    showTip(target&&rect.width<=90?{text:target.getAttribute('aria-label')!,top:target.getBoundingClientRect().top+5,left:rect.right+5}:undefined)
  }
  const [collapsed, setCollapsed] = useState(false)
  const { dark, toggle, user, profile } = useSession()
  const {pathname} = useLocation()
  const page = pathname === '/analytics/forecast' ? 'Forecasts' : pathname === '/account/security' ? 'Account & Security' : pathname.slice(1)
  const drawer = useRef<HTMLDialogElement>(null)
  const close = () => drawer.current?.close()
  return <div className={dark ? 'dark shell' : 'shell'}>
    <a className="sr-only focus:not-sr-only focus:absolute focus:z-10 bg-card" href="#main">Skip to content</a>
    {tip&&<span role="tooltip" className="fixed z-50 rounded-lg bg-primary text-primary-foreground px-3 py-2 text-sm pointer-events-none" style={{left:tip.left,top:tip.top}}>{tip.text}</span>}
    <aside onFocus={hint} onMouseOver={hint} onMouseLeave={()=>showTip(undefined)} onBlur={()=>showTip(undefined)} onScroll={()=>showTip(undefined)} onKeyDown={e=>{if(e.key==='Escape')showTip(undefined)}} className={collapsed ? 'rail' : ''}>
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
      <header className="flex items-center gap-1 sm:gap-2 bg-card border-b px-2 sm:px-4 md:px-8 h-17">
        <Button className="md:hidden" variant="icon" aria-label="Open navigation" onClick={() => drawer.current?.showModal()}><Menu /></Button>
        <div className="md:hidden"><Brand /></div>
        <div className="hidden md:flex gap-3 items-center text-sm font-semibold">
          <span className="text-muted-foreground font-normal">Workspace</span><ChevronRight size={15}/> <span className="capitalize">{page}</span>
        </div>
        <Button variant="icon" className="ml-auto border rounded-full" aria-label={dark ? 'Use light theme' : 'Use dark theme'}
          onClick={toggle}>
          {dark ? <Sun /> : <Moon />}
        </Button>
        {user && profile?.completed && <Suspense fallback={null}><Centre key={user.uid}/></Suspense>}
        {user ? <AccountMenu key={pathname}/> :
          <Link className="action" to="/login">Sign in</Link>}
      </header>
      <main id="main" className="mx-auto max-w-6xl p-5 md:p-8 xl:p-10"><Outlet /></main>
    </div>
  </div>
}
