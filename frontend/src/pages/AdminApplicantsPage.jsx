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
    fetchRanked()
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
          className="h-4 w-4 rounded border-border"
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
          className="font-medium text-primary underline"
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
          <div className="flex items-center gap-2 min-w-[110px]">
            <div className="h-2 w-16 overflow-hidden rounded-full bg-muted">
              <div
                className="h-full bg-primary"
                style={{ width: `${Math.min(100, Math.max(0, row.overall_score))}%` }}
              />
            </div>
            <span className="font-mono text-xs font-semibold">{row.overall_score}</span>
          </div>
        ) : (
          <span className="text-xs text-muted-foreground">—</span>
        ),
    },
    {
      key: 'must_have_ratio',
      header: 'Must-Have',
      render: (row) => (
        <span className="font-mono text-xs">{row.must_have_ratio || '—'}</span>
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
          className="rounded-md border border-border bg-card px-2 py-1 text-xs text-foreground"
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
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold text-foreground">
            Ranked Applicants {data.job_title ? `— ${data.job_title}` : ''}
          </h1>
          <p className="mt-1 text-sm font-medium text-primary">
            Scores support, not replace, your decision.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="primary"
            size="sm"
            disabled={analyzing}
            onClick={() => handleAnalyze(null)}
          >
            Analyze all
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

      {/* Filters & Sorting */}
      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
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
            <label className="flex items-center gap-2 text-sm text-foreground cursor-pointer">
              <input
                type="checkbox"
                checked={missingMustHaveOnly}
                onChange={(e) => {
                  setMissingMustHaveOnly(e.target.checked)
                  setPage(1)
                }}
                className="h-4 w-4 rounded border-border"
              />
              <span>Missing must-have only</span>
            </label>
          </div>
        </div>
      </Card>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm font-medium text-destructive"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Spinner label="Loading ranked applicants..." />
        </div>
      ) : (
        <Card>
          <Table
            columns={columns}
            rows={data.items || []}
            rowKey="application_id"
            emptyMessage="No applicants match the current filters."
          />

          <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground">
            <span>
              Page {page} of {totalPages} ({data.total || 0} total)
            </span>
            <div className="flex gap-2">
              <Button
                variant="ghost"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                variant="ghost"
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
