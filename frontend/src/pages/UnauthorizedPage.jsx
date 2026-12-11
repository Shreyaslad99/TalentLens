
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { Button, Card } from '../components'

export default function UnauthorizedPage() {
  const { role } = useAuth()
  const location = useLocation()
  const required = location.state?.requiredRoles

  const homePath =
    role === 'admin' ? '/admin/ranked' : role === 'candidate' ? '/jobs' : '/login'

  return (
    <div className="mx-auto flex min-h-[65vh] max-w-xl items-center justify-center py-12">
      <Card className="w-full text-center">
        <div className="mx-auto mb-5 flex h-20 w-20 items-center justify-center rounded-3xl bg-amber-100">
          <svg
            className="h-9 w-9 text-amber-700"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 9v4" />
            <path d="M12 17h.01" />
            <path d="M10.3 3.9 2.7 17a2 2 0 0 0 1.7 3h15.2a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
          </svg>
        </div>

        <span className="inline-flex rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
          Access restricted
        </span>

        <h1 className="mt-5 font-heading text-2xl font-bold tracking-tight text-foreground">
          You don't have access to this page
        </h1>

        <p className="mx-auto mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
          You do not have permission to view that page with your current role.
          Please visit the workspace available to your account.
        </p>

        <div className="mt-6 rounded-xl border border-border bg-muted/30 p-4 text-left">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Access details
          </p>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="text-muted-foreground">Signed in as</span>
            <span className="rounded-full bg-primary/10 px-3 py-1 font-semibold capitalize text-primary">
              {role}
            </span>
          </div>

          {Array.isArray(required) && required.length > 0 && (
            <div className="mt-3 flex flex-wrap items-start justify-between gap-2 border-t border-border pt-3 text-sm">
              <span className="text-muted-foreground">Required role</span>
              <span className="text-right font-semibold text-foreground">
                {required.join(' or ')}
              </span>
            </div>
          )}
        </div>

        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Link to={homePath}>
            <Button variant="primary" size="lg">
              Go to your workspace
            </Button>
          </Link>

          {role === 'guest' && (
            <Link to="/login">
              <Button variant="secondary" size="lg">
                Sign In
              </Button>
            </Link>
          )}
        </div>

        <div className="mt-7 border-t border-border pt-4">
          <p className="text-xs text-muted-foreground">
            TalentLens · Smarter hiring, better decisions.
          </p>
        </div>
      </Card>
    </div>
  )
}
