import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { adminApi, jobsApi } from '../api/client'
import { Button, Card, EmptyState, Spinner, StatusBadge, Table } from '../components'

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
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading company jobs..." />
      </div>
    )
  }

  const columns = [
    {
      key: 'title',
      header: 'Job Title',
      render: (row) => (
        <div>
          <div className="font-medium text-foreground">{row.title}</div>
          <div className="text-xs text-muted-foreground">{row.location}</div>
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
        <span className="font-mono text-sm text-foreground">{counts[row.id] ?? 0}</span>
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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground">Company Jobs</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Scores support, not replace, your decision.
          </p>
        </div>
        <Link to="/admin/jobs/new">
          <Button variant="primary">New job</Button>
        </Link>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm font-medium text-destructive"
        >
          {error}
        </div>
      )}

      {!error && jobs.length === 0 ? (
        <EmptyState
          title="No jobs created yet"
          description="Create your first job posting to start receiving and screening applications."
          action={
            <Link to="/admin/jobs/new">
              <Button variant="primary">New job</Button>
            </Link>
          }
        />
      ) : (
        <Card>
          <Table columns={columns} rows={jobs} rowKey="id" />
        </Card>
      )}
    </div>
  )
}
