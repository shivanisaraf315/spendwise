import { NavLink } from 'react-router'
import { Calculator, ShieldCheck } from 'lucide-react'
import './stress.css'
export function LabNav() {
  return (
    <nav aria-label="Financial Decision Lab" className="labNav">
      <NavLink end to="/decision-lab">
        <Calculator size={17} />
        Purchase Simulator
      </NavLink>
      <NavLink to="/decision-lab/stress">
        <ShieldCheck size={17} />
        Financial Stress Test
      </NavLink>
    </nav>
  )
}
