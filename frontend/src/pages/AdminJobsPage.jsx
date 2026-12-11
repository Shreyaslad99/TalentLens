
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { adminApi, jobsApi } from '../api/client'
import { Badge, Button, Card, EmptyState, Spinner, StatusBadge, Table } from '../components'

export default function AdminJobsPage() {
  const [jobs, setJobs] = useState([])
  const [counts, setCounts] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)

    jobsApi
      .listAdmin()
      .then(async (data) => {
        if (!active) return

        const list = Array.isArray(data) ? data : []
        setJobs(list)
        setError('')

        const entries = await Promise.all(
          list.map(async (job) => {
            try {
              const res = await adminApi.getRanked(job.id, { page: 1, page_size: 1 })
              return [job.id, res?.total ?? 0]
            } catch {
              return [job.id, 0]
            }
          }),
        )

        if (active) {
          setCounts(Object.fromEntries(entries))
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load company jobs.')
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
        <Spinner label="Loading company jobs..." />
      </div>
    )
  }

  const columns = [
    {
      key: 'title',
      header: 'Job Title',
      render: (row) => (
        <div className="min-w-[150px]">
          <div className="font-semibold text-foreground">{row.title}</div>
          <div className="mt-1 text-xs text-muted-foreground">{row.location}</div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'applicants',
      header: 'Applicants',
      render: (row) => (
        <span className="inline-flex min-w-9 items-center justify-center rounded-lg bg-blue-50 px-3 py-1.5 font-mono text-sm font-bold text-primary">
          {counts[row.id] ?? 0}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (row) => (
        <div className="flex flex-wrap gap-2">
          <Link to={`/admin/jobs/${row.id}/applicants`}>
            <Button variant="primary" size="sm">
              Applicants
            </Button>
          </Link>
          <Link to={`/admin/jobs/${row.id}/edit`}>
            <Button variant="secondary" size="sm">
              Edit
            </Button>
          </Link>
        </div>
      ),
    },
  ]

  const totalApplicants = Object.values(counts).reduce(
    (total, count) => total + count,
    0,
  )

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border border-blue-100 bg-gradient-to-br from-blue-950 via-blue-900 to-indigo-800 px-6 py-9 text-white shadow-xl shadow-blue-950/10 sm:px-9 sm:py-11">
        <div className="pointer-events-none absolute -right-16 -top-20 h-64 w-64 rounded-full bg-teal-400/15 blur-3xl" />

        <div className="relative z-10 flex flex-col justify-between gap-6 sm:flex-row sm:items-end">
          <div className="max-w-xl">
            <Badge variant="info" className="border-white/20 bg-white/10 text-blue-100">
              RECRUITER WORKSPACE
            </Badge>

            <h1 className="mt-5 font-heading text-3xl font-extrabold tracking-tight sm:text-4xl">
              Manage your
              <span className="block text-teal-300">job openings.</span>
            </h1>

            <p className="mt-3 text-sm leading-7 text-blue-100 sm:text-base">
              Create job opportunities, manage existing listings, and keep track
              of incoming applications from one place.
            </p>
          </div>

          <Link to="/admin/jobs/new" className="relative shrink-0">
            <Button variant="accent" size="lg">
              <span aria-hidden="true">+</span>
              Create new job
            </Button>
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-muted-foreground">
              Total job listings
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
                <rect x="3" y="7" width="18" height="13" rx="2" />
                <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18" />
              </svg>
            </span>
          </div>
          <p className="mt-3 font-heading text-3xl font-extrabold tabular-nums text-foreground">
            {jobs.length}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Company job postings
          </p>
        </div>

        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-muted-foreground">
              Total applicants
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
                <circle cx="9" cy="8" r="3.5" />
                <path d="M2.5 20v-1.5A5.5 5.5 0 0 1 8 13h2a5.5 5.5 0 0 1 5.5 5.5V20M16 5.5a3.5 3.5 0 0 1 0 6.8M17 14h.5a4 4 0 0 1 4 4v2" />
              </svg>
            </span>
          </div>
          <p className="mt-3 font-heading text-3xl font-extrabold tabular-nums text-foreground">
            {totalApplicants}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Across the listed jobs
          </p>
        </div>
      </section>

      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
              Job management
            </p>
            <h2 className="mt-2 font-heading text-xl font-bold text-foreground">
              Company Jobs
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              View and manage your company's job listings.
            </p>
          </div>

          <Badge variant="info">
            {jobs.length} {jobs.length === 1 ? 'job' : 'jobs'}
          </Badge>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm font-medium text-destructive"
          >
            {error}
          </div>
        )}

        {!error && jobs.length === 0 ? (
          <Card className="border-dashed border-border py-8">
            <EmptyState
              title="No jobs created yet"
              description="Create your first job posting to start receiving and screening applications."
              action={
                <Link to="/admin/jobs/new">
                  <Button variant="primary">Create your first job</Button>
                </Link>
              }
            />
          </Card>
        ) : (
          <Card className="overflow-hidden p-0">
            <div className="border-b border-border px-5 py-4 sm:px-6">
              <h3 className="font-heading text-base font-bold text-foreground">
                All job listings
              </h3>
              <p className="mt-1 text-xs text-muted-foreground">
                Manage applicants, job details, and listing status.
              </p>
            </div>
            <div className="p-3 sm:p-5">
              <Table columns={columns} rows={jobs} rowKey="id" />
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
              Responsible hiring
            </h3>
            <p className="mt-1 text-sm leading-6 text-teal-900/80">
              TalentLens provides insights to support your recruitment process.
              Scores support, not replace, your decision.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
