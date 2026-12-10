import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { adminApi, applicationsApi } from '../api/client'
import {
  Badge,
  Button,
  Card,
  ScoreGauge,
  Select,
  Spinner,
  StatusBadge,
  Table,
  Toast,
} from '../components'

const APP_STATUSES = [
  'Received',
  'Under review',
  'Shortlisted',
  'Not selected',
  'Interview',
  'Offered',
  'Rejected',
  'Hired',
  'Withdrawn',
]

const LABEL_BADGE_VARIANT = {
  strong: 'success',
  partial: 'warning',
  gap: 'danger',
}

export default function AdminApplicationDetailPage() {
  const { id } = useParams()
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [updatingStatus, setUpdatingStatus] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    adminApi
      .getApplicationDetail(id)
      .then((data) => {
        if (active) {
          setDetail(data)
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load application detail.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [id])

  const handleStatusChange = async (newStatus) => {
    setUpdatingStatus(true)
    try {
      await applicationsApi.updateStatus(id, newStatus)
      setDetail((prev) => (prev ? { ...prev, status: newStatus } : prev))
      setToast(`Status updated to "${newStatus}".`)
    } catch (err) {
      setError(err.message || 'Failed to update status.')
    } finally {
      setUpdatingStatus(false)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading application details..." />
      </div>
    )
  }

  if (error || !detail) {
    return (
      <Card title="Application Unavailable">
        <p className="text-sm text-destructive">{error || 'Application not found.'}</p>
        <div className="mt-4">
          <Link to="/admin">
            <Button variant="secondary">Back to Admin</Button>
          </Link>
        </div>
      </Card>
    )
  }

  const sb = detail.skill_breakdown || {}
  const matched = sb.matched_skills || []
  const missingMust = sb.missing_must_have || []
  const missingNice = sb.missing_nice_to_have || []
  const extraSkills = sb.extra_skills || []

  const reqRows = (detail.requirement_evidence || []).map((ev, idx) => ({
    id: idx,
    requirement: ev.requirement,
    closestLine: ev.top_evidence?.[0]?.text || 'No close line found',
    score: ev.score,
    label: ev.label || 'gap',
  }))

  const reqColumns = [
    { key: 'requirement', header: 'Requirement' },
    { key: 'closestLine', header: 'Closest Resume Line' },
    {
      key: 'score',
      header: 'Score',
      render: (row) => (
        <span className="font-mono text-xs">{Math.round((row.score || 0) * 100)}%</span>
      ),
    },
    {
      key: 'label',
      header: 'Match',
      render: (row) => (
        <Badge variant={LABEL_BADGE_VARIANT[row.label] || 'neutral'}>{row.label}</Badge>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground">
            {detail.candidate_email} — {detail.job_title}
          </h1>
          <p className="mt-1 text-sm font-medium text-primary">
            Scores support, not replace, your decision.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a href={adminApi.downloadResumeUrl(detail.application_id)} download>
            <Button variant="secondary" size="sm">
              Download original resume
            </Button>
          </a>
          <Link to={`/admin/jobs/${detail.job_id}/applicants`}>
            <Button variant="ghost" size="sm">
              Back to applicants
            </Button>
          </Link>
        </div>
      </div>

      {/* Top summary row */}
      <div className="grid gap-6 md:grid-cols-3">
        <ScoreGauge score={detail.overall_score || 0} label="Overall Match" />

        <Card title="Decision & Status" className="md:col-span-2">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs text-muted-foreground">Analysis State</p>
              <div className="mt-1">
                <StatusBadge status={detail.analysis_state} />
              </div>
              <p className="mt-3 text-xs text-muted-foreground">
                Semantic: <strong className="font-mono">{detail.semantic_score ?? '—'}%</strong> |
                Skills: <strong className="font-mono">{detail.skill_coverage ?? '—'}%</strong> |
                Must-have: <strong className="font-mono">{detail.must_have_ratio || '—'}</strong>
              </p>
            </div>
            <Select
              label="Application Status"
              disabled={updatingStatus}
              value={detail.status}
              onChange={(e) => handleStatusChange(e.target.value)}
              options={APP_STATUSES.map((s) => ({ value: s, label: s }))}
            />
          </div>
        </Card>
      </div>

      {/* Skill Gap */}
      <Card title="Skill Gap Analysis">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Matched
            </h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {matched.length ? (
                matched.map((s) => (
                  <Badge key={s} variant="success">
                    {s}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-muted-foreground">None</span>
              )}
            </div>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Missing Must-Have
            </h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {missingMust.length ? (
                missingMust.map((s) => (
                  <Badge key={s} variant="danger">
                    {s}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-muted-foreground">None</span>
              )}
            </div>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Missing Nice-to-Have
            </h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {missingNice.length ? (
                missingNice.map((s) => (
                  <Badge key={s} variant="warning">
                    {s}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-muted-foreground">None</span>
              )}
            </div>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Extra Skills
            </h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {extraSkills.length ? (
                extraSkills.map((s) => (
                  <Badge key={s} variant="neutral">
                    {s}
                  </Badge>
                ))
              ) : (
                <span className="text-xs text-muted-foreground">None</span>
              )}
            </div>
          </div>
        </div>
      </Card>

      {/* Flags */}
      <Card title="Advisory Flags">
        {Array.isArray(detail.flags) && detail.flags.length > 0 ? (
          <ul className="space-y-2">
            {detail.flags.map((f, idx) => (
              <li
                key={`${f.code}-${idx}`}
                className="flex flex-wrap items-start gap-2 rounded-md border border-border bg-background px-3 py-2 text-sm"
              >
                <Badge variant={f.severity === 'high' ? 'danger' : 'warning'}>{f.code}</Badge>
                <span className="text-foreground">{f.reason}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">No advisory flags detected.</p>
        )}
      </Card>

      {/* Per-requirement evidence */}
      <Card title="Per-Requirement Evidence">
        <Table
          columns={reqColumns}
          rows={reqRows}
          rowKey="id"
          emptyMessage="No requirement evidence available yet."
        />
      </Card>

      {/* Masked Resume Text */}
      <Card
        title="PII-Masked Resume Text"
        subtitle="Personal identifiers were masked before scoring."
      >
        <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg border border-border bg-background p-4 font-mono text-xs text-foreground">
          {detail.masked_text || 'No masked text available.'}
        </pre>
      </Card>

      <Toast message={toast} onClose={() => setToast('')} />
    </div>
  )
}
