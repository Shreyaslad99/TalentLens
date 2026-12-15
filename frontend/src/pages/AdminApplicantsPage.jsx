
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { adminApi, applicationsApi } from '../api/client'
import {
  Badge,
  Button,
  Card,
  Input,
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

export default function AdminApplicantsPage() {
  const { id: jobId } = useParams()
  const navigate = useNavigate()

  const [data, setData] = useState({ job_title: '', total: 0, items: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')

  const [sortBy, setSortBy] = useState('overall_score')
  const [sortDir, setSortDir] = useState('desc')
  const [statusFilter, setStatusFilter] = useState('')
  const [analysisState, setAnalysisState] = useState('')
  const [minScore, setMinScore] = useState('')
  const [missingMustHaveOnly, setMissingMustHaveOnly] = useState(false)
  const [page, setPage] = useState(1)
  const pageSize = 20

  const [selectedIds, setSelectedIds] = useState([])
  const [analyzing, setAnalyzing] = useState(false)

  const fetchRanked = useCallback(async () => {
    setLoading(true)
    try {
      const res = await adminApi.getRanked(jobId, {
        sort_by: sortBy,
        sort_dir: sortDir,
        status: statusFilter || undefined,
        analysis_state: analysisState || undefined,
        min_score: minScore !== '' ? minScore : undefined,
        missing_must_have_only: missingMustHaveOnly ? 'true' : undefined,
        page,
        page_size: pageSize,
      })
      setData(res || { job_title: '', total: 0, items: [] })
      setError('')
    } catch (err) {
      setError(err.message || 'Failed to load ranked applicants.')
    } finally {
      setLoading(false)
    }
  }, [jobId, sortBy, sortDir, statusFilter, analysisState, minScore, missingMustHaveOnly, page])

  useEffect(() => {
    let active = true

    queueMicrotask(() => {
      if (active) fetchRanked()
    })

    return () => {
      active = false
    }
  }, [fetchRanked])

  const toggleSelect = (appId) => {
    setSelectedIds((prev) =>
      prev.includes(appId) ? prev.filter((x) => x !== appId) : [...prev, appId],
    )
  }

  const handleAnalyze = async (ids = null) => {
    setAnalyzing(true)
    try {
      const res = await adminApi.analyzeJob(jobId, { applicationIds: ids })
      setToast(`Queued ${res?.queued ?? 0} application(s) for analysis.`)
      await fetchRanked()
    } catch (err) {
      setError(err.message || 'Failed to queue analysis.')
    } finally {
      setAnalyzing(false)
    }
  }

  const handleStatusChange = async (applicationId, newStatus) => {
    try {
      await applicationsApi.updateStatus(applicationId, newStatus)
      setToast(`Status updated to "${newStatus}".`)
      await fetchRanked()
    } catch (err) {
      setError(err.message || 'Failed to update status.')
    }
  }

  const exportParams = new URLSearchParams()
  exportParams.set('sort_by', sortBy)
  exportParams.set('sort_dir', sortDir)
  if (statusFilter) exportParams.set('status', statusFilter)
  if (analysisState) exportParams.set('analysis_state', analysisState)
  if (minScore !== '') exportParams.set('min_score', minScore)
  if (missingMustHaveOnly) exportParams.set('missing_must_have_only', 'true')
  const exportCsvUrl = `/api/admin/jobs/${jobId}/export.csv?${exportParams.toString()}`

  const totalPages = Math.max(1, Math.ceil((data.total || 0) / pageSize))

  const columns = [
    {
      key: 'select',
      header: 'Select',
      render: (row) => (
        <input
          type="checkbox"
          aria-label={`Select ${row.candidate_email}`}
          checked={selectedIds.includes(row.application_id)}
          onChange={() => toggleSelect(row.application_id)}
          className="h-4 w-4 rounded border-border accent-primary"
        />
      ),
    },
    {
      key: 'rank',
      header: 'Rank',
      render: (row) => (
        <span className="font-mono font-semibold text-foreground">
          {row.rank ?? '—'}
        </span>
      ),
    },
    {
      key: 'candidate_email',
      header: 'Candidate',
      render: (row) => (
        <Link
          to={`/admin/applications/${row.application_id}`}
          className="font-semibold text-primary transition-colors hover:text-accent hover:underline"
        >
          {row.candidate_email}
        </Link>
      ),
    },
    {
      key: 'overall_score',
      header: 'Score',
      render: (row) =>
        row.overall_score !== null && row.overall_score !== undefined ? (
          <div className="flex min-w-[120px] items-center gap-2">
            <div className="h-2 w-16 overflow-hidden rounded-full bg-muted">
              <div
                className="h-full rounded-full bg-gradient-to-r from-primary to-accent transition-all"
                style={{ width: `${Math.min(100, Math.max(0, row.overall_score))}%` }}
              />
            </div>
            <span className="font-mono text-xs font-bold text-foreground">
              {row.overall_score}
            </span>
          </div>
        ) : (
          <span className="text-xs text-muted-foreground">—</span>
        ),
    },
    {
      key: 'must_have_ratio',
      header: 'Must-Have',
      render: (row) => (
        <span className="font-mono text-xs font-medium">
          {row.must_have_ratio || '—'}
        </span>
      ),
    },
    {
      key: 'flags',
      header: 'Flags',
      render: (row) =>
        Array.isArray(row.flags) && row.flags.length > 0 ? (
          <div className="flex flex-wrap gap-1">
            {row.flags.map((f, idx) => (
              <Badge
                key={`${f.code}-${idx}`}
                variant={f.severity === 'high' ? 'danger' : 'warning'}
              >
                {f.code}
              </Badge>
            ))}
          </div>
        ) : (
          <span className="text-xs text-muted-foreground">None</span>
        ),
    },
    {
      key: 'analysis_state',
      header: 'Analysis',
      render: (row) => <StatusBadge status={row.analysis_state} />,
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => (
        <select
          aria-label={`Status for ${row.candidate_email}`}
          value={row.status}
          onChange={(e) => handleStatusChange(row.application_id, e.target.value)}
          className="max-w-[150px] rounded-xl border border-border bg-card px-3 py-2 text-xs font-medium text-foreground outline-none transition focus:border-primary focus:ring-2 focus:ring-primary/15"
        >
          {APP_STATUSES.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
      ),
    },
    {
      key: 'detail',
      header: 'Detail',
      render: (row) => (
        <Link to={`/admin/applications/${row.application_id}`}>
          <Button variant="ghost" size="sm">
            Inspect
          </Button>
        </Link>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-3xl border border-primary/10 bg-gradient-to-br from-primary/[0.08] via-card to-accent/[0.07] p-6 shadow-sm sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-20 h-64 w-64 rounded-full bg-accent/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 right-1/3 h-48 w-48 rounded-full bg-primary/10 blur-3xl" />

        <div className="relative flex flex-col justify-between gap-6 xl:flex-row xl:items-start">
          <div className="max-w-2xl">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <Badge variant="info">Recruitment workspace</Badge>
              <Badge variant="neutral">Human-led decisions</Badge>
            </div>

            <p className="mb-2 text-xs font-bold uppercase tracking-[0.18em] text-primary">
              Applicant management
            </p>

            <h1 className="font-heading text-2xl font-extrabold tracking-tight text-foreground sm:text-3xl">
              Ranked Applicants
            </h1>

            {data.job_title && (
              <p className="mt-2 text-lg font-semibold text-muted-foreground">
                {data.job_title}
              </p>
            )}

            <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground">
              Review applicant rankings, monitor analysis progress, and manage
              application stages from one workspace.
            </p>

            <p className="mt-3 text-xs font-semibold text-primary">
              Scores support, not replace, your decision.
            </p>
          </div>

          <div className="relative flex flex-wrap gap-2 xl:max-w-[540px] xl:justify-end">
            <Button
              variant="primary"
              size="sm"
              disabled={analyzing}
              onClick={() => handleAnalyze(null)}
            >
              {analyzing ? 'Queuing...' : 'Analyze all'}
            </Button>

            <Button
              variant="secondary"
              size="sm"
              disabled={analyzing || selectedIds.length === 0}
              onClick={() => handleAnalyze(selectedIds)}
            >
              Analyze selected ({selectedIds.length})
            </Button>

            <Button
              variant="secondary"
              size="sm"
              disabled={selectedIds.length < 2 || selectedIds.length > 3}
              onClick={() =>
                navigate(`/admin/compare?jobId=${jobId}&ids=${selectedIds.join(',')}`)
              }
            >
              Compare (2–3)
            </Button>

            <a href={exportCsvUrl} download={`job_${jobId}_candidates.csv`}>
              <Button variant="ghost" size="sm">
                Export CSV
              </Button>
            </a>
          </div>
        </div>

        <div className="relative mt-7 grid grid-cols-2 gap-3 border-t border-border/70 pt-5 sm:grid-cols-3">
          <div>
            <p className="text-xs font-medium text-muted-foreground">Total applicants</p>
            <p className="mt-1 font-heading text-2xl font-extrabold tabular-nums text-foreground">
              {data.total || 0}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-muted-foreground">Current page</p>
            <p className="mt-1 font-heading text-2xl font-extrabold tabular-nums text-foreground">
              {page} <span className="text-base font-semibold text-muted-foreground">/ {totalPages}</span>
            </p>
          </div>
          <div className="col-span-2 sm:col-span-1">
            <p className="text-xs font-medium text-muted-foreground">Selected for actions</p>
            <p className="mt-1 font-heading text-2xl font-extrabold tabular-nums text-foreground">
              {selectedIds.length}
            </p>
          </div>
        </div>
      </section>

      <Card
        title="Filter and sort applicants"
        subtitle="Refine the applicant list using the available criteria."
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          <Select
            label="Sort by"
            value={sortBy}
            onChange={(e) => {
              setSortBy(e.target.value)
              setPage(1)
            }}
            options={[
              { value: 'overall_score', label: 'Overall Score' },
              { value: 'semantic_score', label: 'Semantic Score' },
              { value: 'skill_coverage', label: 'Skill Coverage' },
              { value: 'must_have_coverage', label: 'Must-Have Coverage' },
              { value: 'created_at', label: 'Applied Date' },
              { value: 'status', label: 'Status' },
            ]}
          />

          <Select
            label="Order"
            value={sortDir}
            onChange={(e) => {
              setSortDir(e.target.value)
              setPage(1)
            }}
            options={[
              { value: 'desc', label: 'Descending' },
              { value: 'asc', label: 'Ascending' },
            ]}
          />

          <Select
            label="Status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value)
              setPage(1)
            }}
            options={[
              { value: '', label: 'All statuses' },
              ...APP_STATUSES.map((s) => ({ value: s, label: s })),
            ]}
          />

          <Select
            label="Analysis state"
            value={analysisState}
            onChange={(e) => {
              setAnalysisState(e.target.value)
              setPage(1)
            }}
            options={[
              { value: '', label: 'All states' },
              { value: 'done', label: 'Done' },
              { value: 'pending', label: 'Pending' },
              { value: 'running', label: 'Running' },
              { value: 'failed', label: 'Failed' },
            ]}
          />

          <Input
            label="Minimum score"
            type="number"
            min="0"
            max="100"
            value={minScore}
            onChange={(e) => {
              setMinScore(e.target.value)
              setPage(1)
            }}
            placeholder="0 - 100"
          />

          <div className="flex items-end pb-2">
            <label className="flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-border bg-muted/40 px-3 text-sm font-medium text-foreground transition hover:border-primary/30">
              <input
                type="checkbox"
                checked={missingMustHaveOnly}
                onChange={(e) => {
                  setMissingMustHaveOnly(e.target.checked)
                  setPage(1)
                }}
                className="h-4 w-4 rounded border-border accent-primary"
              />
              <span>Missing must-have only</span>
            </label>
          </div>
        </div>
      </Card>

      {error && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm font-medium text-destructive"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError('')}
            className="shrink-0 font-bold"
            aria-label="Dismiss error"
          >
            ×
          </button>
        </div>
      )}

      {loading ? (
        <Card>
          <div className="flex min-h-[30vh] flex-col items-center justify-center gap-3">
            <Spinner label="Loading ranked applicants..." />
            <p className="text-xs text-muted-foreground">
              Please wait while the applicant list is loaded.
            </p>
          </div>
        </Card>
      ) : (
        <Card
          title="Applicant list"
          subtitle={`Showing results for the current filters. ${data.total || 0} applicant(s) found.`}
        >
          <div className="overflow-x-auto">
            <Table
              columns={columns}
              rows={data.items || []}
              rowKey="application_id"
              emptyMessage="No applicants match the current filters."
            />
          </div>

          <div className="mt-5 flex flex-col gap-3 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm font-semibold text-foreground">
                Page {page} of {totalPages}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {data.total || 0} total applicant(s)
              </p>
            </div>

            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </Card>
      )}

      <Toast message={toast} onClose={() => setToast('')} />
    </div>
  )
}
