
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { adminApi } from '../api/client'
import { Badge, Button, Card, EmptyState, Spinner } from '../components'

const LABEL_BADGE_VARIANT = {
  strong: 'success',
  partial: 'warning',
  gap: 'danger',
}

export default function AdminComparePage() {
  const [searchParams] = useSearchParams()
  const idsParam = searchParams.get('ids') || ''
  const jobIdParam = searchParams.get('jobId') || ''

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (!active) return
    const ids = idsParam
      .split(',')
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isInteger(n) && n > 0)

    if (ids.length < 2 || ids.length > 3) {
      setLoading(false)
      setError('Select 2 or 3 applications to compare (e.g. /admin/compare?ids=1,2).')
      return undefined
    }

    setLoading(true)

    const loadComparison = async () => {
      try {
        let resolvedJobId = jobIdParam ? Number(jobIdParam) : null
        if (!resolvedJobId) {
          const first = await adminApi.getApplicationDetail(ids[0])
          resolvedJobId = first?.job_id
        }
        if (!resolvedJobId) {
          throw new Error('Could not determine job ID for comparison.')
        }
        const res = await adminApi.compareCandidates(resolvedJobId, ids)
        if (active) {
          setData(res)
          setError('')
        }
      } catch (err) {
        if (active) setError(err.message || 'Failed to load candidate comparison.')
      } finally {
        if (active) setLoading(false)
      }
    }

    loadComparison()
    })
    return () => {
      active = false
    }
  }, [idsParam, jobIdParam])

  if (loading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Comparing candidates..." />
      </div>
    )
  }

  if (error || !data) {
    return (
      <EmptyState
        title="Comparison Unavailable"
        description={error || 'Unable to load comparison.'}
        action={
          <Link to="/admin">
            <Button variant="primary">Back to jobs</Button>
          </Link>
        }
      />
    )
  }

  const candidates = data.candidates || []
  const requirementRows = data.requirement_rows || []

  return (
    <div className="space-y-6">
      {/* Page heading */}
      <section className="relative overflow-hidden rounded-3xl border border-primary/10 bg-gradient-to-br from-primary/[0.08] via-card to-accent/[0.07] p-6 shadow-sm sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-20 h-64 w-64 rounded-full bg-accent/10 blur-3xl" />

        <div className="relative">
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <Badge variant="info">Candidate comparison</Badge>
            <Badge variant="neutral">{candidates.length} candidates</Badge>
          </div>

          <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">
            Recruitment workspace
          </p>

          <h1 className="mt-2 font-heading text-2xl font-extrabold tracking-tight text-foreground sm:text-3xl">
            Compare Candidates
          </h1>

          <p className="mt-2 text-lg font-semibold text-muted-foreground">
            {data.job_title}
          </p>

          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">
            Review candidate scores and requirement-level evidence side by side
            to support a consistent, informed assessment.
          </p>

          <p className="mt-3 text-xs font-semibold text-primary">
            Scores support, not replace, your decision.
          </p>

          <div className="mt-6">
            <Link to={`/admin/jobs/${data.job_id}/applicants`}>
              <Button variant="secondary" size="sm">
                Back to applicants
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Candidate overview */}
      <section className="space-y-4">
        <div>
          <h2 className="font-heading text-lg font-bold tracking-tight text-foreground">
            Candidate overview
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            A quick overview of the selected applicants.
          </p>
        </div>

        <div className={`grid gap-4 ${candidates.length === 2 ? 'md:grid-cols-2' : 'md:grid-cols-3'}`}>
          {candidates.map((c, index) => (
            <Card
              key={c.application_id}
              className="relative overflow-hidden"
            >
              <div className="absolute right-0 top-0 h-20 w-20 rounded-bl-full bg-primary/[0.04]" />

              <div className="relative">
                <div className="mb-4 flex items-center justify-between gap-2">
                  <Badge variant="info">Candidate {index + 1}</Badge>
                  <StatusBadgeFallback status={c.status} />
                </div>

                <h3 className="break-words text-sm font-bold leading-6 text-foreground">
                  {c.candidate_email}
                </h3>

                <div className="mt-5 rounded-xl border border-primary/10 bg-primary/[0.04] p-4">
                  <p className="text-xs font-semibold text-muted-foreground">
                    Overall score
                  </p>
                  <p className="mt-1 font-heading text-3xl font-extrabold tracking-tight text-primary">
                    {c.overall_score ?? '—'}
                    <span className="ml-1 text-sm font-semibold text-muted-foreground">
                      %
                    </span>
                  </p>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-xl bg-muted/50 p-3">
                    <p className="text-xs text-muted-foreground">Semantic</p>
                    <p className="mt-1 font-mono text-lg font-bold text-foreground">
                      {c.semantic_score ?? '—'}
                      {c.semantic_score !== null && c.semantic_score !== undefined ? '%' : ''}
                    </p>
                  </div>

                  <div className="rounded-xl bg-muted/50 p-3">
                    <p className="text-xs text-muted-foreground">Must-have</p>
                    <p className="mt-1 font-mono text-lg font-bold text-foreground">
                      {c.must_have_ratio || '—'}
                    </p>
                  </div>
                </div>

                <div className="mt-4 border-t border-border pt-3">
                  <Link
                    to={`/admin/applications/${c.application_id}`}
                    className="text-xs font-semibold text-primary transition-colors hover:text-accent hover:underline"
                  >
                    Inspect full application →
                  </Link>
                </div>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {/* Requirement comparison */}
      <Card
        title="Requirement-by-Requirement Comparison"
        subtitle="Compare how each candidate matches the job requirements using the available resume evidence."
      >
        {requirementRows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[650px] border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/60">
                  <th className="sticky left-0 z-10 min-w-[180px] bg-muted/60 px-4 py-4 text-xs font-bold uppercase tracking-wide text-muted-foreground">
                    Requirement
                  </th>

                  {candidates.map((c, index) => (
                    <th
                      key={c.application_id}
                      className="min-w-[220px] px-4 py-4 text-xs font-bold uppercase tracking-wide text-muted-foreground"
                    >
                      <div className="mb-1 text-primary">
                        Candidate {index + 1}
                      </div>
                      <span className="normal-case tracking-normal">
                        {c.candidate_email}
                      </span>
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody className="divide-y divide-border">
                {requirementRows.map((row, idx) => (
                  <tr
                    key={idx}
                    className="transition-colors hover:bg-muted/20"
                  >
                    <td className="sticky left-0 z-10 bg-card px-4 py-4 align-top font-semibold text-foreground">
                      {row.requirement}
                    </td>

                    {(row.results || []).map((cell) => (
                      <td
                        key={cell.application_id}
                        className="px-4 py-4 align-top"
                      >
                        <div className="space-y-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge
                              variant={LABEL_BADGE_VARIANT[cell.label] || 'neutral'}
                            >
                              {cell.label}
                            </Badge>

                            <span className="font-mono text-xs font-bold text-foreground">
                              {cell.score !== null && cell.score !== undefined
                                ? `${Math.round(cell.score * 100)}%`
                                : '—'}
                            </span>
                          </div>

                          <div className="rounded-lg bg-muted/40 p-3">
                            <p className="text-xs leading-5 text-muted-foreground">
                              {cell.closest_line || 'No matching line'}
                            </p>
                          </div>
                        </div>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-border bg-muted/20 px-4 py-8 text-center">
            <p className="text-sm font-medium text-foreground">
              No requirement comparison available.
            </p>
          </div>
        )}
      </Card>
    </div>
  )
}

function StatusBadgeFallback({ status }) {
  return (
    <span className="max-w-[140px] truncate rounded-full border border-border bg-muted px-2.5 py-1 text-xs font-semibold text-muted-foreground">
      {status || 'Unknown'}
    </span>
  )
}
