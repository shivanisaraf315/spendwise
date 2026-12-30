import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { authenticated } from '../identity/firebase'
import { useSession } from '../identity/Session'
import { displayDate, inr } from '../ledger/model'
export function PlanSummary() {
  const { user } = useSession()
  const { data: r, isError } = useQuery({
    queryKey: ['planSummary', user!.uid],
    queryFn: () =>
      authenticated<{
        goals: number
        allocated: string
        outstanding: string
        next: string | null
      }>(user!, '/planning/summary', 'GET'),
    gcTime: 0,
    retry: 1,
  })
  if (isError)
    return (
      <small>
        Planning summary unavailable. <Link to="/savings">Review plans</Link>
      </small>
    )
  if (!r) return null
  return (
    <div className="spread callout">
      <Link to="/savings">
        {r.goals
          ? r.goals + ' goals · ' + inr(r.allocated) + ' allocated'
          : 'Plan savings'}{' '}
        →
      </Link>
      <Link to="/loans">
        {r.next
          ? inr(r.outstanding) + ' in loans · due ' + displayDate(r.next)
          : 'Loans & EMI'}{' '}
        →
      </Link>
    </div>
  )
}
