
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { Button, Card, Input } from '../components'

function ShieldIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      className="h-6 w-6"
      aria-hidden="true"
    >
      <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" />
      <path d="m9 12 2 2 4-4" />
    </svg>
  )
}

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [apiError, setApiError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setApiError('')

    const errors = {}

    if (!identifier.trim()) {
      errors.identifier = 'Email or admin identifier is required.'
    }

    if (!password) {
      errors.password = 'Password is required.'
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      return
    }

    setFieldErrors({})
    setSubmitting(true)

    try {
      const user = await login({
        identifier: identifier.trim(),
        password,
      })

      if (user.role === 'admin') {
        navigate('/admin', { replace: true })
      } else {
        navigate('/jobs', { replace: true })
      }
    } catch (err) {
      setApiError(
        err.message || 'Sign in failed. Please check your credentials.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="relative isolate mx-auto flex min-h-[75vh] max-w-5xl items-center justify-center overflow-hidden px-4 py-12 sm:py-16">

      {/* Background decoration */}
      <div className="pointer-events-none absolute -left-32 top-10 -z-10 h-72 w-72 rounded-full bg-blue-200/30 blur-3xl" />
      <div className="pointer-events-none absolute -right-32 bottom-10 -z-10 h-72 w-72 rounded-full bg-indigo-200/30 blur-3xl" />

      <div className="grid w-full max-w-4xl items-center gap-10 lg:grid-cols-2">

        {/* Left information section */}
        <div className="hidden lg:block">
          <div className="mb-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-700 text-white shadow-lg shadow-blue-600/20">
            <ShieldIcon />
          </div>

          <p className="text-xs font-bold uppercase tracking-[0.2em] text-blue-600">
            Welcome to TalentLens
          </p>

          <h1 className="mt-4 max-w-md font-heading text-4xl font-extrabold leading-tight tracking-tight text-slate-950">
            Your next opportunity starts here.
          </h1>

          <p className="mt-5 max-w-md text-base leading-8 text-slate-500">
            Sign in to explore opportunities, review your applications
            and understand how your resume aligns with job requirements.
          </p>

          <div className="mt-9 space-y-5">
            {[
              'Explore relevant job opportunities',
              'Track your application progress',
              'Get transparent resume insights',
            ].map((item) => (
              <div key={item} className="flex items-center gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                  <svg viewBox="0 0 20 20" fill="none" className="h-3.5 w-3.5" stroke="currentColor" strokeWidth="2.5">
                    <path d="m4 10 4 4 8-8" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
                <span className="text-sm font-medium text-slate-600">
                  {item}
                </span>
              </div>
            ))}
          </div>

          <div className="mt-10 rounded-2xl border border-blue-100 bg-blue-50/70 p-5">
            <p className="text-sm font-bold text-blue-900">
              Privacy-first by design
            </p>
            <p className="mt-2 text-xs leading-6 text-blue-800/75">
              TalentLens supports informed hiring decisions while keeping
              human judgment at the centre.
            </p>
          </div>
        </div>

        {/* Login form */}
        <div className="w-full">
          <div className="mb-6 text-center lg:hidden">
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-700 text-white shadow-lg shadow-blue-600/20">
              <ShieldIcon />
            </div>
            <h1 className="font-heading text-2xl font-extrabold text-slate-950">
              Welcome to TalentLens
            </h1>
            <p className="mt-2 text-sm text-slate-500">
              Sign in to continue your journey.
            </p>
          </div>

          <Card className="rounded-3xl border-slate-200/80 p-6 shadow-xl shadow-blue-950/[0.05] sm:p-8">
            <div className="mb-7">
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-blue-600">
                Your account
              </p>

              <h2 className="mt-2 font-heading text-2xl font-extrabold tracking-tight text-slate-950">
                Sign in
              </h2>

              <p className="mt-2 text-sm leading-6 text-slate-500">
                Sign in with your candidate email or recruiter identifier.
              </p>
            </div>

            <form onSubmit={handleSubmit} noValidate className="space-y-5">
              {apiError && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700"
                >
                  {apiError}
                </div>
              )}

              <Input
                label="Email or Admin Identifier"
                type="text"
                autoComplete="username"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                error={fieldErrors.identifier}
                placeholder="you@example.com or admin123"
              />

              <Input
                label="Password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                error={fieldErrors.password}
                placeholder="Enter your password"
              />

              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="w-full"
                disabled={submitting}
              >
                {submitting ? 'Signing in...' : 'Sign In'}
                {!submitting && (
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    className="h-4 w-4"
                    aria-hidden="true"
                  >
                    <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </Button>

              <div className="relative py-2">
                <div className="absolute inset-0 flex items-center">
                  <div className="w-full border-t border-slate-100" />
                </div>
                <div className="relative flex justify-center">
                  <span className="bg-white px-3 text-xs text-slate-400">
                    New to TalentLens?
                  </span>
                </div>
              </div>

              <p className="text-center text-sm text-slate-500">
                Don't have a candidate account?{' '}
                <Link
                  to="/register"
                  className="font-bold text-blue-700 underline-offset-4 hover:underline"
                >
                  Create an account
                </Link>
              </p>
            </form>
          </Card>

          <p className="mt-5 text-center text-xs leading-5 text-slate-400">
            Secure access to your TalentLens account.
            <br />
            Human-led hiring. Transparent insights.
          </p>
        </div>
      </div>
    </div>
  )
}
