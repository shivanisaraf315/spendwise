import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Link } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from './components/Layout'
import { Dashboard } from './features/dashboard/Dashboard'
import '@fontsource-variable/inter/index.css'
import './styles.css'

const client = new QueryClient()
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="*" element={<Link className="underline" to="/">Page unavailable. Return to dashboard</Link>} />
        </Route>
      </Routes>
    </BrowserRouter>
  </QueryClientProvider>,
)
