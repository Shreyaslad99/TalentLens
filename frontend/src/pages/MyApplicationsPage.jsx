
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { applicationsApi } from '../api/client'
import { Button, Card, EmptyState, Spinner, StatusBadge, Table } from '../components'

function formatTimestamp(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString()
}

export default function MyApplicationsPage() {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)

    applicationsApi
      .myApplications()
      .then((data) => {
        if (active) {
          // Keep only safe candidate-facing fields.
          // Never store or display scores or flags.
          const safeRows = (Array.isArray(data) ? data : []).map((item, idx) => ({
            id: `${item.job_title || 'job'}-${idx}`,
            job_title: item.job_title,
            status: item.status,
            last_change: item.last_change,
          }))

          setApplications(safeRows)
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load your applications.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  if (loading) {
    return (
      <div className="flex min-h-[45vh] items-center justify-center">
        <Spinner label="Loading your applications..." />
      </div>
    )
  }

  const columns = [
    {
      key: 'job_title',
      header: 'Position',
      render: (row) => (
        <span className="font-semibold text-foreground">
          {row.job_title || 'Untitled position'}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Application status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'last_change',
      header: 'Last updated',
      render: (row) => (
        <span className="text-xs font-medium text-muted-foreground">
          {formatTimestamp(row.last_change)}
        </span>
      ),
    },
  ]

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border border-blue-100 bg-gradient-to-br from-blue-950 via-blue-900 to-indigo-800 px-6 py-9 text-white shadow-xl shadow-blue-950/10 sm:px-9 sm:py-11">
        <div className="pointer-events-none absolute -right-16 -top-20 h-64 w-64 rounded-full bg-teal-400/15 blur-3xl" />

        <div className="relative z-10 flex flex-col justify-between gap-6 sm:flex-row sm:items-end">
          <div className="max-w-xl">
            <Badge variant="info" className="border-white/20 bg-white/10 text-blue-100">
              CANDIDATE DASHBOARD
            </Badge>

            <h1 className="mt-5 font-heading text-3xl font-extrabold tracking-tight sm:text-4xl">
              My applications
            </h1>

            <p className="mt-3 text-sm leading-7 text-blue-100 sm:text-base">
              Keep track of your applications and stay updated on your career journey.
              Your hiring decisions are always made by human recruiters.
            </p>
          </div>

          <Link to="/jobs" className="relative shrink-0">
            <Button variant="accent" size="lg">
              Explore open jobs
              <span aria-hidden="true">→</span>
            </Button>
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-muted-foreground">
              Total applications
            </p>
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-primary">
              <svg
                viewBox="0 0 24 24"
                className="h-5 w-5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                aria-hidden="true"
              >
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
                <path d="M14 2v6h6M8 13h8M8 17h8" />
              </svg>
            </span>
          </div>
          <p className="mt-3 font-heading text-3xl font-extrabold tabular-nums text-foreground">
            {applications.length}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Applications submitted
          </p>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-muted-foreground">
              Hiring process
            </p>
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
              <svg
                viewBox="0 0 24 24"
                className="h-5 w-5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                aria-hidden="true"
              >
                <path d="M12 3 5 6v5c0 4.5 2.8 8 7 10 4.2-2 7-5.5 7-10V6l-7-3Z" />
                <path d="m9 12 2 2 4-4" />
              </svg>
            </span>
          </div>
          <p className="mt-3 font-heading text-xl font-bold text-foreground">
            Human reviewed
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Recruiters make the hiring decisions
          </p>
        </div>
      </section>

      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
              Your activity
            </p>
            <h2 className="mt-2 font-heading text-xl font-bold text-foreground">
              Application history
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              View the latest status of your submitted applications.
            </p>
          </div>

          <Badge variant="info">
            {applications.length} {applications.length === 1 ? 'application' : 'applications'}
          </Badge>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm font-medium text-destructive"
          >
            <p className="font-bold">Unable to load applications</p>
            <p className="mt-1 font-normal">{error}</p>
          </div>
        )}

        {!error && applications.length === 0 ? (
          <Card className="border-dashed border-border py-8">
            <EmptyState
              title="No applications yet"
              description="Your application history will appear here after you apply for an open position."
              action={
                <Link to="/jobs">
                  <Button variant="primary">
                    Explore open positions
                    <span aria-hidden="true">→</span>
                  </Button>
                </Link>
              }
            />
          </Card>
        ) : (
          <Card className="overflow-hidden p-0">
            <div className="border-b border-border px-5 py-4 sm:px-6">
              <h3 className="font-heading text-base font-bold text-foreground">
                Submitted applications
              </h3>
              <p className="mt-1 text-xs text-muted-foreground">
                Your status and last updated date for each position.
              </p>
            </div>
            <div className="p-3 sm:p-5">
              <Table columns={columns} rows={applications} rowKey="id" />
            </div>
          </Card>
        )}
      </section>

      <section className="rounded-2xl border border-teal-100 bg-teal-50/60 px-5 py-5">
        <div className="flex items-start gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-teal-700 shadow-sm">
            <svg
              viewBox="0 0 24 24"
              className="h-5 w-5"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              aria-hidden="true"
            >
              <path d="M12 3 5 6v5c0 4.5 2.8 8 7 10 4.2-2 7-5.5 7-10V6l-7-3Z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
          </span>
          <div>
            <h3 className="text-sm font-bold text-teal-950">
              Fairness and transparency
            </h3>
            <p className="mt-1 text-sm leading-6 text-teal-900/80">
              TalentLens provides insights to support recruiters. Automated
              assessments do not independently determine hiring outcomes.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
  