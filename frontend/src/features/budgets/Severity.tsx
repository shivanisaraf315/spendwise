import { CircleAlert, CalendarClock, TriangleAlert } from 'lucide-react'

export function Severity({ event }: { event: string }) {
  const urgent = event.endsWith(':Overspent') || event.endsWith(':overdue')
  const reminder = /^(Bill|EMI):.*:due$/.test(event)
  const Icon = urgent ? CircleAlert : reminder ? CalendarClock : TriangleAlert
  const level = urgent ? 'Urgent' : reminder ? 'Reminder' : 'Warning'
  return (
    <span className="bpSeverity" data-severity={level}>
      <Icon size={17} aria-hidden="true" />
      {level}
    </span>
  )
}
