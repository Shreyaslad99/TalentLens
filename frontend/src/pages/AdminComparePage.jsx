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
    const ids = idsParam
      .split(',')
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isInteger(n) && n > 0)

    if (ids.length < 2 || ids.length > 3) {
      setLoading(false)
      setError('Select 2 or 3 applications to compare (e.g. /admin/compare?ids=1,2).')
      return undefined
    }

    let active = true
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
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground">
            Compare Candidates — {data.job_title}
          </h1>
          <p className="mt-1 text-sm font-medium text-primary">
            Scores support, not replace, your decision.
          </p>
        </div>
        <Link to={`/admin/jobs/${data.job_id}/applicants`}>
          <Button variant="secondary" size="sm">
            Back to applicants
          </Button>
        </Link>
      </div>

      {/* Candidate overview cards */}
      <div className="grid gap-4 md:grid-cols-3">
        {candidates.map((c) => (
          <Card key={c.application_id} title={c.candidate_email} subtitle={`Status: ${c.status}`}>
            <div className="space-y-1 text-sm">
              <p>
                Overall: <strong className="font-mono">{c.overall_score ?? '—'}%</strong>
              </p>
              <p>
                Semantic: <strong className="font-mono">{c.semantic_score ?? '—'}%</strong>
              </p>
              <p>
                Must-have: <strong className="font-mono">{c.must_have_ratio || '—'}</strong>
              </p>
            </div>
          </Card>
        ))}
      </div>

      {/* Side-by-side requirement table */}
      <Card title="Requirement-by-Requirement Comparison">
        <div className="w-full overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="border-b border-border bg-muted text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Requirement</th>
                {candidates.map((c) => (
                  <th key={c.application_id} className="px-4 py-3">
                    {c.candidate_email}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {requirementRows.map((row, idx) => (
                <tr key={idx}>
                  <td className="px-4 py-3 font-medium text-foreground align-top">
                    {row.requirement}
                  </td>
                  {(row.results || []).map((cell) => (
                    <td key={cell.application_id} className="px-4 py-3 align-top">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <Badge variant={LABEL_BADGE_VARIANT[cell.label] || 'neutral'}>
                            {cell.label}
                          </Badge>
                          <span className="font-mono text-xs text-muted-foreground">
                            {cell.score !== null && cell.score !== undefined
                              ? `${Math.round(cell.score * 100)}%`
                              : '—'}
                          </span>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {cell.closest_line || 'No matching line'}
                        </p>
                      </div>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
