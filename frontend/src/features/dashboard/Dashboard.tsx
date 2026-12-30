import { useQuery } from '@tanstack/react-query'
import { Activity, Database, RefreshCw, Server, CircleAlert, LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { getHealth } from '@/lib/api'
import { config } from '@/lib/config'
import { Link, useLocation } from 'react-router'
import { useSession } from '@/features/identity/Session'

function Loading() {
  return <span className="flex gap-2 items-center"><LoaderCircle className="motion-safe:animate-spin" /> Checking…</span>
}

function ConnectionError({ message }: { message: string }) {
  return <p role="alert" className="flex items-center gap-2 mt-4 text-sm"><CircleAlert /> {message}</p>
}

export function Dashboard() {
  const {profile} = useSession()
  const privateView = useLocation().pathname === '/dashboard' && profile?.completed
  const query = useQuery({
    queryKey: ['health'], queryFn: getHealth, retry: false, refetchInterval: 30000,
    // An offline check must fail visibly instead of pausing with a stale success.
    networkMode: 'always', refetchOnReconnect: 'always',
  })
  const {data, isFetching, error} = query
  const database = error ? 'Unknown' : data === 'not_configured' ? 'Not configured'
    : data === 'connected' ? 'Connected' : 'Unavailable'
  return <>
    <p className="eyebrow flex items-center gap-2"><Activity /> System overview</p>
    <h1 className="text-3xl sm:text-4xl font-bold tracking-tight mt-2 mb-6">Dashboard</h1>
    <section className="hero relative overflow-hidden rounded-2xl p-6 sm:p-9">
      <svg aria-hidden="true" viewBox="0 0 500 220" preserveAspectRatio="none" className="absolute right-0 bottom-0 h-full w-2/3">
        {Array.from({length: 29}, (_, i) =>
          <path key={i} d={`M0 ${235+i} C160 ${215-i*5} 230 ${30+i*9} 340 ${102+i*3} S460 ${25+i*5} 550 ${-10+i*6}`}
            stroke="currentColor" opacity={0.65-i*0.018} fill="none" />)}
      </svg>
      <div className="relative max-w-md">
        <span className="rounded-full bg-primary px-3 py-1 text-xs font-bold text-primary-foreground">Phase 3</span>
        <h2 className="mt-5 mb-2 font-semibold tracking-tight text-2xl sm:text-3xl break-words">
          {privateView && profile.display_name ? 'Welcome, ' + profile.display_name : 'Welcome to SpendWise'}
        </h2>
        {privateView ? <div className="flex flex-wrap items-center gap-4 mt-4 text-sm font-semibold">
          <Link className="rounded-lg bg-primary px-4 py-3 text-primary-foreground" to="/transactions">Transactions</Link>
          <Link className="underline" to="/accounts">Accounts</Link>
          <Link className="underline" to="/profile">Review your estimates</Link>
        </div> : <p className="text-sm leading-6 text-white/85">Check your workspace connection and try both themes.</p>}
      </div>
    </section>
    <div className="flex flex-wrap items-center justify-between gap-3 mt-8 mb-4">
      <h2 className="text-xl font-bold tracking-tight">Service status</h2>
      <Button onClick={() => query.refetch()} disabled={isFetching}><RefreshCw /> Check again</Button>
    </div>
    <div className="grid gap-4 sm:grid-cols-2" role="status">
      {([['Backend API', Server, error ? 'Check failed' : 'Connected'],
         ['PostgreSQL', Database, database]] as const).map(([label, Icon, status]) =>
        <Card key={label}>
          <h3 className="flex items-center gap-3 font-medium text-sm">
            <span className="rounded-xl bg-secondary p-3"><Icon /></span>{label}
          </h3>
          <div className="text-2xl font-semibold tracking-tight mt-5">{isFetching ? <Loading /> : status}</div>
          <p className="mt-2 text-sm text-muted-foreground">
            {label === 'Backend API' ? 'FastAPI · GET /api/v1/health' :
              data === 'not_configured' && !error ? 'Optional during local development' : 'Reported by the API'}
          </p>
        </Card>)}
    </div>
    {error && <ConnectionError message={error.message} />}
    <Card className="mt-4">
      <label className="text-sm font-semibold">Health endpoint
        <Input readOnly value={config.api + '/health'} className="mt-3 font-mono" />
      </label>
      <p className="mt-3 text-xs text-muted-foreground">Checks automatically every 30 seconds while this tab is active.</p>
    </Card>
  </>
}
