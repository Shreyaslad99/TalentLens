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
          // Whitelist only safe candidate-facing fields; never store or display scores/flags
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
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading your applications..." />
      </div>
    )
  }

  const columns = [
    { key: 'job_title', header: 'Job Title' },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'last_change',
      header: 'Last Updated',
      render: (row) => (
        <span className="text-xs text-muted-foreground">{formatTimestamp(row.last_change)}</span>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground">My applications</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Current application status only. A human recruiter makes every hiring decision.
          </p>
        </div>
        <Link to="/jobs">
          <Button variant="secondary">Browse open jobs</Button>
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

      {!error && applications.length === 0 ? (
        <EmptyState
          title="No applications yet"
          description="Browse open positions and submit your resume to track your status here."
          action={
            <Link to="/jobs">
              <Button variant="primary">View open jobs</Button>
            </Link>
          }
        />
      ) : (
        <Card>
          <Table columns={columns} rows={applications} rowKey="id" />
        </Card>
      )}
    </div>
  )
}
