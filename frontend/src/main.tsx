import { createRoot } from 'react-dom/client'
import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Link } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from './components/Layout'
import { SessionProvider, Gate } from './features/identity/Session'
import { AuthPage } from './features/identity/AuthPage'
import { ProfilePage } from './features/identity/ProfilePage'
import { SecurityPage, SettingsPage } from './features/identity/AccountPages'
import { Dashboard } from './features/dashboard/Dashboard'
import { Status } from './features/dashboard/Status'
import '@fontsource-variable/inter/index.css'
import './styles.css'

const client = new QueryClient()
const Reports = lazy(()=>import('./features/reports/Reports'))
const Assistant = lazy(()=>import('./features/assistant/Assistant'))
const Forecast = lazy(()=>import('./features/forecast/Forecast'))
const Budgets = lazy(()=>import('./features/budgets/Budgets'))
const Stress = lazy(()=>import('./features/stress/Stress'))
const DecisionLab = lazy(()=>import('./features/purchases/DecisionLab'))
const Planning = lazy(()=>import('./features/planning/Planning'))
const Ledger = lazy(() => import('./features/ledger/Ledger').then(module => ({default:module.Ledger})))
const ImportPage = lazy(() => import('./features/imports/ImportPage').then(module => ({default:module.ImportPage})))
function LedgerPage({accounts = false}: {accounts?: boolean}) {
  return <Suspense fallback={<p role="status">Loading ledger…</p>}><Ledger accounts={accounts} /></Suspense>
}
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter><SessionProvider>
      <Routes>
        <Route element={<Gate page="guest"/>}>
          <Route path="/" element={<AuthPage key="home" mode="login"/>}/>
          <Route path="/login" element={<AuthPage key="login" mode="login"/>}/>
          <Route path="/register" element={<AuthPage key="register" mode="register"/>}/>
          <Route path="/forgot-password" element={<AuthPage key="forgot" mode="forgot"/>}/>
        </Route>
        <Route path="/auth/action" element={<AuthPage mode={new URLSearchParams(location.search).get('mode') === 'verifyEmail' ? 'confirm' : 'reset'}/>}/>
        <Route element={<Gate page="verify"/>}>
          <Route path="/verify" element={<AuthPage mode="verify"/>}/>
        </Route>
        <Route element={<Layout />}>
          <Route path="/status" element={<Status />} />
          <Route element={<Gate page="account"/>}>
            <Route path="/account/security" element={<SecurityPage />}/>
            <Route path="/settings" element={<SettingsPage />}/>
          </Route>
          <Route element={<Gate page="onboarding"/>}>
            <Route path="/onboarding" element={<ProfilePage onboarding/>}/>
          </Route>
          <Route element={<Gate page="private"/>}>
            <Route path="/decision-lab/stress" element={<Suspense fallback={<p role="status">Loading stress test…</p>}><Stress/></Suspense>}/>
            <Route path="/decision-lab" element={<Suspense fallback={<p role="status">Loading decision lab…</p>}><DecisionLab/></Suspense>}/>
            {['savings','loans'].map(page=><Route key={page} path={'/'+page} element={<Suspense fallback={<p role="status">Loading plans…</p>}><Planning key={page} loans={page==='loans'}/></Suspense>}/>)}
            <Route path="/budgets" element={<Suspense fallback={<p>Loading budgets...</p>}><Budgets/></Suspense>}/>
            <Route path="/accounts" element={<LedgerPage key="accounts" accounts />} />
            <Route path="/transactions" element={<LedgerPage key="transactions" />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/analytics/forecast" element={<Suspense fallback={<p role="status">Loading forecasts...</p>}><Forecast/></Suspense>}/>
            <Route path="/reports" element={<Suspense fallback={<p role="status">Loading reports...</p>}><Reports/></Suspense>}/>
            <Route path="/assistant" element={<Suspense fallback={<p role="status">Loading assistant...</p>}><Assistant/></Suspense>}/>
            <Route path="/analytics" element={<Dashboard key="analytics" analytics />} />
            <Route path="/imports" element={<Suspense fallback={<p role="status">Loading import…</p>}><ImportPage /></Suspense>} />
            <Route path="/profile" element={<ProfilePage />}/>
          </Route>
          <Route path="*" element={<Link className="underline" to="/">Page unavailable. Return home</Link>} />
        </Route>
      </Routes>
    </SessionProvider></BrowserRouter>
  </QueryClientProvider>,
)
