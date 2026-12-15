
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
    queueMicrotask(() => {
      if (!active) return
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
        <p className="text-sm text-destructive">
          {error || 'Application not found.'}
        </p>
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
        <span className="font-mono text-xs font-semibold">
          {Math.round((row.score || 0) * 100)}%
        </span>
      ),
    },
    {
      key: 'label',
      header: 'Match',
      render: (row) => (
        <Badge variant={LABEL_BADGE_VARIANT[row.label] || 'neutral'}>
          {row.label}
        </Badge>
      ),
    },
  ]

  const skillGroups = [
    {
      title: 'Matched',
      description: 'Skills found in the resume',
      skills: matched,
      variant: 'success',
      marker: 'bg-emerald-500',
    },
    {
      title: 'Missing Must-Have',
      description: 'Required skills not identified',
      skills: missingMust,
      variant: 'danger',
      marker: 'bg-red-500',
    },
    {
      title: 'Missing Nice-to-Have',
      description: 'Additional skills not identified',
      skills: missingNice,
      variant: 'warning',
      marker: 'bg-amber-500',
    },
    {
      title: 'Extra Skills',
      description: 'Other skills identified',
      skills: extraSkills,
      variant: 'neutral',
      marker: 'bg-slate-400',
    },
  ]

  return (
    <div className="space-y-6">
      {/* Applicant heading */}
      <section className="relative overflow-hidden rounded-3xl border border-primary/10 bg-gradient-to-br from-primary/[0.08] via-card to-accent/[0.07] p-6 shadow-sm sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-20 h-64 w-64 rounded-full bg-accent/10 blur-3xl" />
        <div className="relative">
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <Badge variant="info">Application review</Badge>
            <StatusBadge status={detail.analysis_state} />
          </div>

          <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">
            Candidate profile
          </p>

          <h1 className="mt-2 break-words font-heading text-2xl font-extrabold tracking-tight text-foreground sm:text-3xl">
            {detail.candidate_email}
          </h1>

          <p className="mt-2 text-sm font-medium text-muted-foreground">
            {detail.job_title}
          </p>

          <p className="mt-4 max-w-2xl text-sm leading-6 text-muted-foreground">
            Review the candidate's matching skills, requirement evidence,
            analysis results, and application status.
          </p>

          <p className="mt-3 text-xs font-semibold text-primary">
            Scores support, not replace, your decision.
          </p>

          <div className="mt-6 flex flex-wrap gap-2 border-t border-border/70 pt-5">
            <a href={adminApi.downloadResumeUrl(detail.application_id)} download>
              <Button variant="primary" size="sm">
                Download original resume
              </Button>
            </a>

            <Link to={`/admin/jobs/${detail.job_id}/applicants`}>
              <Button variant="secondary" size="sm">
                Back to applicants
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Score and status overview */}
      <div className="grid items-stretch gap-5 lg:grid-cols-3">
        <div className="flex items-center justify-center rounded-2xl border border-border/80 bg-card p-5 shadow-sm">
          <ScoreGauge
            score={detail.overall_score || 0}
            label="Overall Match"
          />
        </div>

        <Card
          title="Decision & Status"
          subtitle="Manage the current application stage."
          className="lg:col-span-2"
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="rounded-xl border border-border bg-muted/30 p-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Analysis State
              </p>
              <div className="mt-2">
                <StatusBadge status={detail.analysis_state} />
              </div>
              <p className="mt-3 text-xs leading-5 text-muted-foreground">
                Current analysis status for this application.
              </p>
            </div>

            <div>
              <Select
                label="Application Status"
                disabled={updatingStatus}
                value={detail.status}
                onChange={(e) => handleStatusChange(e.target.value)}
                options={APP_STATUSES.map((s) => ({
                  value: s,
                  label: s,
                }))}
              />
              {updatingStatus && (
                <p className="mt-2 text-xs text-muted-foreground">
                  Updating application status...
                </p>
              )}
            </div>
          </div>

          <div className="mt-5 grid grid-cols-3 gap-3 border-t border-border pt-5">
            <div>
              <p className="text-xs text-muted-foreground">Semantic</p>
              <p className="mt-1 font-mono text-lg font-bold text-foreground">
                {detail.semantic_score ?? '—'}%
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Skills</p>
              <p className="mt-1 font-mono text-lg font-bold text-foreground">
                {detail.skill_coverage ?? '—'}%
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Must-have</p>
              <p className="mt-1 font-mono text-lg font-bold text-foreground">
                {detail.must_have_ratio || '—'}
              </p>
            </div>
          </div>
        </Card>
      </div>

      {/* Skill gap analysis */}
      <Card
        title="Skill Gap Analysis"
        subtitle="A breakdown of the skills identified during resume analysis."
      >
        <div className="grid gap-4 sm:grid-cols-2">
          {skillGroups.map((group) => (
            <div
              key={group.title}
              className="rounded-2xl border border-border bg-background/70 p-4 transition-colors hover:border-primary/20"
            >
              <div className="flex items-start gap-3">
                <span
                  className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${group.marker}`}
                />
                <div className="min-w-0">
                  <h3 className="text-sm font-bold text-foreground">
                    {group.title}
                  </h3>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {group.description}
                  </p>
                </div>
                <span className="ml-auto rounded-lg bg-muted px-2 py-1 font-mono text-xs font-bold text-foreground">
                  {group.skills.length}
                </span>
              </div>

              <div className="mt-4 flex flex-wrap gap-1.5">
                {group.skills.length ? (
                  group.skills.map((s) => (
                    <Badge key={s} variant={group.variant}>
                      {s}
                    </Badge>
                  ))
                ) : (
                  <span className="text-xs text-muted-foreground">None</span>
                )}
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Advisory flags */}
      <Card
        title="Advisory Flags"
        subtitle="Review these indicators as part of the overall assessment."
      >
        {Array.isArray(detail.flags) && detail.flags.length > 0 ? (
          <ul className="space-y-3">
            {detail.flags.map((f, idx) => (
              <li
                key={`${f.code}-${idx}`}
                className="flex flex-wrap items-start gap-3 rounded-xl border border-border bg-background px-4 py-3"
              >
                <Badge variant={f.severity === 'high' ? 'danger' : 'warning'}>
                  {f.code}
                </Badge>
                <span className="min-w-0 flex-1 text-sm leading-6 text-foreground">
                  {f.reason}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="rounded-xl border border-dashed border-border bg-muted/20 px-4 py-6 text-center">
            <p className="text-sm font-medium text-foreground">
              No advisory flags detected.
            </p>
          </div>
        )}
      </Card>

      {/* Requirement evidence */}
      <Card
        title="Per-Requirement Evidence"
        subtitle="Compare each job requirement with the closest available resume evidence."
      >
        <div className="overflow-x-auto">
          <Table
            columns={reqColumns}
            rows={reqRows}
            rowKey="id"
            emptyMessage="No requirement evidence available yet."
          />
        </div>
      </Card>

      {/* Masked resume text */}
      <Card
        title="PII-Masked Resume Text"
        subtitle="Personal identifiers were masked before scoring."
      >
        <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-xl border border-border bg-muted/30 p-4 font-mono text-xs leading-6 text-foreground">
          {detail.masked_text || 'No masked text available.'}
        </pre>
      </Card>

      <Toast message={toast} onClose={() => setToast('')} />
    </div>
  )
}
