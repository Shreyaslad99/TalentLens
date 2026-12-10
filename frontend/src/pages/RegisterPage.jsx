import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { Button, Card, Input } from '../components'

export default function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [consent, setConsent] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})
  const [apiError, setApiError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setApiError('')

    const errors = {}
    if (!email.trim()) {
      errors.email = 'Email is required.'
    }
    if (!password || password.length < 8) {
      errors.password = 'Password must be at least 8 characters.'
    }
    if (!consent) {
      errors.consent = 'You must consent to software analysis of your resume to register.'
    }
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      return
    }

    setFieldErrors({})
    setSubmitting(true)
    try {
      await register({ email: email.trim(), password, consent })
      navigate('/jobs', { replace: true })
    } catch (err) {
      setApiError(err.message || 'Registration failed. Please check your details.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-md py-8">
      <Card
        title="Candidate Registration"
        subtitle="Create a candidate account to apply for jobs and run private resume self-checks."
      >
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {apiError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive"
            >
              {apiError}
            </div>
          )}

          <Input
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={fieldErrors.email}
            placeholder="you@example.com"
          />

          <Input
            label="Password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={fieldErrors.password}
            hint="Minimum 8 characters"
            placeholder="At least 8 characters"
          />

          <div className="space-y-1.5">
            <label className="flex items-start gap-2.5 text-sm text-foreground cursor-pointer">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                aria-invalid={Boolean(fieldErrors.consent)}
                className="mt-1 h-4 w-4 rounded border-border text-primary"
              />
              <span>
                I understand that my resumes are analyzed by software (with personal identifiers
                masked before scoring) and that a human makes every hiring decision.
              </span>
            </label>
            {fieldErrors.consent && (
              <p role="alert" className="text-xs font-medium text-destructive">
                {fieldErrors.consent}
              </p>
            )}
          </div>

          <Button type="submit" variant="primary" className="w-full" disabled={submitting}>
            {submitting ? 'Creating account...' : 'Create Candidate Account'}
          </Button>

          <p className="text-center text-xs text-muted-foreground">
            Already have an account?{' '}
            <Link to="/login" className="font-medium text-primary underline">
              Sign In
            </Link>
          </p>
        </form>
      </Card>
    </div>
  )
}
