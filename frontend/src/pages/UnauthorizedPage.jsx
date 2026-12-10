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
    <div className="mx-auto max-w-lg py-8">
      <Card
        title="Access Restricted"
        subtitle="You do not have permission to view that page with your current role."
      >
        <div className="space-y-4 text-sm text-muted-foreground">
          <p>
            Signed in as <strong className="text-foreground">{role}</strong>
            {Array.isArray(required) && required.length > 0
              ? ` (required: ${required.join(' or ')})`
              : ''}
            .
          </p>
          <div className="flex flex-wrap gap-2">
            <Link to={homePath}>
              <Button variant="primary">Go to your workspace</Button>
            </Link>
            {role === 'guest' && (
              <Link to="/login">
                <Button variant="secondary">Sign In</Button>
              </Link>
            )}
          </div>
        </div>
      </Card>
    </div>
  )
}
