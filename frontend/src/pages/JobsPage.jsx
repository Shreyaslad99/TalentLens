import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { jobsApi } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { Badge, Button, Card, EmptyState, Spinner } from '../components'

export default function JobsPage() {
  const { role } = useAuth()
  const [jobs, setJobs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    jobsApi
      .listPublic()
      .then((data) => {
        if (active) {
          setJobs(Array.isArray(data) ? data : [])
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load open jobs.')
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
        <Spinner label="Loading open positions..." />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground">Open Positions</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Public job summaries only. A human recruiter reviews every application.
          </p>
        </div>
        {role === 'candidate' && (
          <Link to="/self-check">
            <Button variant="secondary">Private Self-Check</Button>
          </Link>
        )}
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
          title="No open positions right now"
          description="Check back soon or run a private resume self-check against your own job description."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {jobs.map((job) => (
            <Card
              key={job.id}
              title={job.title}
              subtitle={job.location}
              actions={
                <Link to={role === 'candidate' ? `/apply/${job.id}` : '/login'}>
                  <Button variant="primary" size="sm">
                    Apply
                  </Button>
                </Link>
              }
            >
              <p className="text-sm text-muted-foreground">{job.public_summary}</p>
              {Array.isArray(job.skills) && job.skills.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-1.5" aria-label="Listed skills">
                  {job.skills.map((skill) => {
                    const name = typeof skill === 'string' ? skill : skill?.skill_name
                    if (!name) return null
                    return (
                      <Badge key={name} variant="neutral">
                        {name}
                      </Badge>
                    )
                  })}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
