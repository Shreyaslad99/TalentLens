import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { applicationsApi, jobsApi } from '../api/client'
import { Badge, Button, Card, Dropzone, Spinner } from '../components'

export default function ApplyPage() {
  const { jobId } = useParams()
  const [job, setJob] = useState(null)
  const [loadingJob, setLoadingJob] = useState(true)
  const [loadError, setLoadError] = useState('')

  const [file, setFile] = useState(null)
  const [fileError, setFileError] = useState('')
  const [consent, setConsent] = useState(false)
  const [consentError, setConsentError] = useState('')
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submittedApp, setSubmittedApp] = useState(null)

  useEffect(() => {
    let active = true
    setLoadingJob(true)
    jobsApi
      .getPublic(jobId)
      .then((data) => {
        if (active) {
          setJob(data)
          setLoadError('')
        }
      })
      .catch((err) => {
        if (active) setLoadError(err.message || 'Unable to load job details.')
      })
      .finally(() => {
        if (active) setLoadingJob(false)
      })
    return () => {
      active = false
    }
  }, [jobId])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitError('')

    let hasErr = false
    if (!file) {
      setFileError('Please select a PDF or DOCX resume.')
      hasErr = true
    } else {
      setFileError('')
    }

    if (!consent) {
      setConsentError('Please confirm consent before submitting your application.')
      hasErr = true
    } else {
      setConsentError('')
    }

    if (hasErr) return

    setSubmitting(true)
    try {
      const resp = await applicationsApi.apply({ jobId, consent, file })
      // Intentionally retain only application status & id; never display scores or analysis
      setSubmittedApp({
        applicationId: resp?.application_id,
        status: resp?.status || 'Received',
      })
    } catch (err) {
      setSubmitError(err.message || 'Failed to submit application.')
    } finally {
      setSubmitting(false)
    }
  }

  if (loadingJob) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading job details..." />
      </div>
    )
  }

  if (loadError || !job) {
    return (
      <div className="mx-auto max-w-xl py-8">
        <Card title="Job Unavailable">
          <p className="text-sm text-destructive">{loadError || 'Job not found.'}</p>
          <div className="mt-4">
            <Link to="/jobs">
              <Button variant="secondary">Back to open jobs</Button>
            </Link>
          </div>
        </Card>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Card title={job.title} subtitle={job.location}>
        <p className="text-sm text-foreground">{job.public_summary}</p>
        {Array.isArray(job.skills) && job.skills.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-1.5" aria-label="Role skills">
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

      {submittedApp ? (
        <Card title="Application received">
          <div className="space-y-4 text-sm text-foreground">
            <p>
              Your application for <strong>{job.title}</strong> has been received with status{' '}
              <strong>{submittedApp.status}</strong>. A human recruiter will review your submission.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link to="/applications">
                <Button variant="primary">My applications</Button>
              </Link>
              <Link to="/jobs">
                <Button variant="secondary">Browse more jobs</Button>
              </Link>
            </div>
          </div>
        </Card>
      ) : (
        <Card title="Submit Your Application">
          <form onSubmit={handleSubmit} noValidate className="space-y-5">
            {submitError && (
              <div
                role="alert"
                className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive"
              >
                {submitError}
              </div>
            )}

            <Dropzone
              selectedFile={file}
              error={fileError}
              onFileSelect={(selected, err) => {
                setFile(selected)
                setFileError(err || '')
              }}
            />

            <div className="space-y-1.5">
              <label className="flex items-start gap-2.5 text-sm text-foreground cursor-pointer">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-border text-primary"
                />
                <span>
                  I consent to local resume processing with personal identifiers masked before
                  advisory review by a human recruiter.
                </span>
              </label>
              {consentError && (
                <p role="alert" className="text-xs font-medium text-destructive">
                  {consentError}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" variant="primary" disabled={submitting}>
                {submitting ? 'Submitting...' : 'Apply'}
              </Button>
              <Link to="/jobs">
                <Button variant="ghost">Cancel</Button>
              </Link>
            </div>
          </form>
        </Card>
      )}
    </div>
  )
}
