import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Link } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from './components/Layout'
import { SessionProvider, Gate } from './features/identity/Session'
import { AuthPage } from './features/identity/AuthPage'
import { ProfilePage } from './features/identity/ProfilePage'
import { SecurityPage, SettingsPage } from './features/identity/AccountPages'
import { Dashboard } from './features/dashboard/Dashboard'
import { Ledger } from './features/ledger/Ledger'
import '@fontsource-variable/inter/index.css'
import './styles.css'

const client = new QueryClient()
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
          <Route path="/status" element={<Dashboard />} />
          <Route element={<Gate page="account"/>}>
            <Route path="/account/security" element={<SecurityPage />}/>
            <Route path="/settings" element={<SettingsPage />}/>
          </Route>
          <Route element={<Gate page="onboarding"/>}>
            <Route path="/onboarding" element={<ProfilePage onboarding/>}/>
          </Route>
          <Route element={<Gate page="private"/>}>
            <Route path="/accounts" element={<Ledger accounts />} />
            <Route path="/transactions" element={<Ledger />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/profile" element={<ProfilePage />}/>
          </Route>
          <Route path="*" element={<Link className="underline" to="/">Page unavailable. Return home</Link>} />
        </Route>
      </Routes>
    </SessionProvider></BrowserRouter>
  </QueryClientProvider>,
)
