
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './useAuth'
import Spinner from '../components/Spinner'

/**
 * UX-only route guard for role-based navigation ('guest', 'candidate', 'admin').
 * Real access control is always enforced on the backend API.
 */
export default function RequireRole({ allowedRoles = [], children }) {
  const { role, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center px-4">
        <div className="flex flex-col items-center gap-3 rounded-2xl border border-border bg-card px-8 py-7 shadow-sm">
          <Spinner label="Checking session..." />
          <p className="text-xs font-medium text-muted-foreground">
            Verifying your access
          </p>
        </div>
      </div>
    )
  }

  if (!allowedRoles.includes(role)) {
    return (
      <Navigate
        to="/unauthorized"
        replace
        state={{
          from: location.pathname,
          currentRole: role,
          requiredRoles: allowedRoles,
        }}
      />
    )
  }

  return children
}
