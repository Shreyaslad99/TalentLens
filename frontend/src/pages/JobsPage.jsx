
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
      <div className="flex min-h-[45vh] items-center justify-center">
        <Spinner label="Finding open opportunities..." />
      </div>
    )
  }

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border border-blue-100 bg-gradient-to-br from-blue-950 via-blue-900 to-indigo-800 px-6 py-10 text-white shadow-xl shadow-blue-950/10 sm:px-10 sm:py-12">
        <div className="pointer-events-none absolute -right-16 -top-24 h-72 w-72 rounded-full bg-teal-400/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 right-1/4 h-64 w-64 rounded-full bg-blue-400/20 blur-3xl" />

        <div className="relative z-10 max-w-2xl">
          <Badge variant="info" className="border-white/20 bg-white/10 text-blue-100">
            CAREER OPPORTUNITIES
          </Badge>

          <h1 className="mt-5 font-heading text-3xl font-extrabold tracking-tight sm:text-4xl lg:text-5xl">
            Find the role where
            <span className="block text-teal-300">you can thrive.</span>
          </h1>

          <p className="mt-4 max-w-xl text-sm leading-7 text-blue-100 sm:text-base">
            Explore open positions, discover opportunities that match your skills,
            and take the next step in your career with TalentLens.
          </p>

          {role === 'candidate' && (
            <div className="mt-7">
              <Link to="/self-check">
                <Button variant="accent" size="lg">
                  Try Private Resume Self-Check
                  <span aria-hidden="true">→</span>
                </Button>
              </Link>
            </div>
          )}
        </div>

        <div className="relative z-10 mt-9 flex flex-wrap gap-5 border-t border-white/15 pt-5 text-xs font-medium text-blue-100 sm:gap-8">
          <span className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-teal-300" />
            Transparent job summaries
          </span>
          <span className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-teal-300" />
            Privacy-conscious process
          </span>
          <span className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-teal-300" />
            Human-led decisions
          </span>
        </div>
      </section>

      <section className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-accent">
              Explore opportunities
            </p>
            <h2 className="mt-2 font-heading text-2xl font-bold tracking-tight text-foreground">
              Open Positions
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Browse available roles and find your next opportunity.
            </p>
          </div>

          <Badge variant="success">
            {jobs.length} {jobs.length === 1 ? 'position' : 'positions'} listed
          </Badge>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border border-destructive/30 bg-destructive/5 px-5 py-4 text-sm font-medium text-destructive"
          >
            <div className="flex items-start gap-3">
              <span className="text-lg" aria-hidden="true">!</span>
              <div>
                <p className="font-bold">Unable to load positions</p>
                <p className="mt-1 font-normal">{error}</p>
              </div>
            </div>
          </div>
        )}

        {!error && jobs.length === 0 ? (
          <Card className="border-dashed border-border bg-card/70 py-8">
            <EmptyState
              title="No open positions right now"
              description="Check back soon or run a private resume self-check against your own job description."
            />
          </Card>
        ) : (
          <div className="grid gap-5 md:grid-cols-2">
            {jobs.map((job) => (
              <Card
                key={job.id}
                className="group flex h-full flex-col transition-all duration-200 hover:-translate-y-1 hover:border-blue-200 hover:shadow-lg hover:shadow-blue-950/[0.06]"
                title={job.title}
                subtitle={job.location || 'Location not specified'}
                actions={
                  <Badge variant="success">
                    Open
                  </Badge>
                }
              >
                <div className="flex flex-1 flex-col">
                  <div className="mb-4 flex items-center gap-2 text-xs font-medium text-muted-foreground">
                    <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-50 text-primary">
                      <svg
                        viewBox="0 0 24 24"
                        className="h-4 w-4"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        aria-hidden="true"
                      >
                        <rect x="3" y="7" width="18" height="13" rx="2" />
                        <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18M10 12v2h4v-2" />
                      </svg>
                    </span>
                    Career opportunity
                  </div>

                  <p className="text-sm leading-7 text-muted-foreground">
                    {job.public_summary || 'Explore this opportunity and learn more about the role.'}
                  </p>

                  {Array.isArray(job.skills) && job.skills.length > 0 && (
                    <div className="mt-5">
                      <p className="mb-2 text-xs font-bold uppercase tracking-wider text-muted-foreground">
                        Key skills
                      </p>
                      <div className="flex flex-wrap gap-2" aria-label="Listed skills">
                        {job.skills.map((skill, index) => {
                          const name =
                            typeof skill === 'string' ? skill : skill?.skill_name

                          if (!name) return null

                          return (
                            <Badge key={`${name}-${index}`} variant="neutral">
                              {name}
                            </Badge>
                          )
                        })}
                      </div>
                    </div>
                  )}

                  <div className="mt-auto border-t border-border/70 pt-5">
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-xs text-muted-foreground">
                        Human-reviewed applications
                      </span>

                      <Link to={role === 'candidate' ? `/apply/${job.id}` : '/login'}>
                        <Button variant="primary" size="sm">
                          Apply Now
                          <span aria-hidden="true">→</span>
                        </Button>
                      </Link>
                    </div>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-2xl border border-teal-100 bg-teal-50/60 px-5 py-5 sm:px-6">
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
              Your application deserves a human review
            </h3>
            <p className="mt-1 text-sm leading-6 text-teal-900/80">
              TalentLens uses resume insights to support recruiters. Automated
              scores are guidance only and do not make hiring decisions.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
