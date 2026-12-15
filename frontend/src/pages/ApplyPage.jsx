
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
    queueMicrotask(() => {
      if (!active) return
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

      // Retain only application status and ID.
      // Never display scores or automated analysis.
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
      <div className="flex min-h-[45vh] items-center justify-center">
        <Spinner label="Preparing your application..." />
      </div>
    )
  }

  if (loadError || !job) {
    return (
      <div className="mx-auto max-w-xl py-12">
        <Card className="text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-red-50 text-2xl text-red-600">
            !
          </div>
          <h1 className="mt-4 font-heading text-xl font-bold text-foreground">
            Job Unavailable
          </h1>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            {loadError || 'Job not found.'}
          </p>
          <div className="mt-6">
            <Link to="/jobs">
              <Button variant="secondary">Back to open jobs</Button>
            </Link>
          </div>
        </Card>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl space-y-7">
      <div>
        <Link
          to="/jobs"
          className="inline-flex items-center gap-2 text-sm font-semibold text-muted-foreground transition-colors hover:text-primary"
        >
          <span aria-hidden="true">←</span>
          Back to open positions
        </Link>

        <div className="mt-5">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-accent">
            Candidate application
          </p>
          <h1 className="mt-2 font-heading text-3xl font-extrabold tracking-tight text-foreground sm:text-4xl">
            Take the next step.
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-7 text-muted-foreground">
            Submit your resume and complete your application. Make sure your
            document is up to date before submitting.
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr] lg:items-start">
        <div className="space-y-5">
          <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-blue-950 via-blue-900 to-indigo-800 p-6 text-white shadow-xl shadow-blue-950/10">
            <div className="pointer-events-none absolute -right-12 -top-12 h-44 w-44 rounded-full bg-teal-400/15 blur-3xl" />

            <div className="relative">
              <Badge variant="info" className="border-white/20 bg-white/10 text-blue-100">
                OPEN POSITION
              </Badge>

              <h2 className="mt-5 font-heading text-2xl font-bold leading-tight">
                {job.title}
              </h2>

              <p className="mt-2 flex items-center gap-2 text-sm text-blue-100">
                <svg
                  viewBox="0 0 24 24"
                  className="h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  aria-hidden="true"
                >
                  <path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" />
                  <circle cx="12" cy="10" r="2.5" />
                </svg>
                {job.location || 'Location not specified'}
              </p>

              <div className="my-6 h-px bg-white/15" />

              <p className="text-xs font-bold uppercase tracking-wider text-blue-200">
                About this role
              </p>
              <p className="mt-3 text-sm leading-7 text-blue-50">
                {job.public_summary || 'Explore this opportunity and learn more about the role.'}
              </p>

              {Array.isArray(job.skills) && job.skills.length > 0 && (
                <div className="mt-6">
                  <p className="mb-3 text-xs font-bold uppercase tracking-wider text-blue-200">
                    Skills for this role
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {job.skills.map((skill, index) => {
                      const name =
                        typeof skill === 'string' ? skill : skill?.skill_name

                      if (!name) return null

                      return (
                        <span
                          key={`${name}-${index}`}
                          className="rounded-full border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-medium text-white"
                        >
                          {name}
                        </span>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          </section>

          <section className="rounded-2xl border border-teal-100 bg-teal-50/70 p-5">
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
                  Your privacy matters
                </h3>
                <p className="mt-1 text-xs leading-6 text-teal-900/80">
                  Personal identifiers are masked before advisory review.
                  A human recruiter reviews your application.
                </p>
              </div>
            </div>
          </section>
        </div>

        <div>
          {submittedApp ? (
            <Card className="overflow-hidden">
              <div className="py-5 text-center">
                <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
                  <svg
                    viewBox="0 0 24 24"
                    className="h-8 w-8"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    aria-hidden="true"
                  >
                    <path d="m5 12 5 5L20 7" />
                  </svg>
                </div>

                <Badge variant="success" className="mt-5">
                  Successfully submitted
                </Badge>

                <h2 className="mt-4 font-heading text-2xl font-bold text-foreground">
                  Application received!
                </h2>

                <p className="mx-auto mt-3 max-w-sm text-sm leading-7 text-muted-foreground">
                  Your application for <strong className="text-foreground">{job.title}</strong> has
                  been received. Its current status is{' '}
                  <strong className="text-foreground">{submittedApp.status}</strong>.
                  A human recruiter will review your submission.
                </p>

                {submittedApp.applicationId && (
                  <div className="mx-auto mt-5 max-w-xs rounded-xl bg-muted/70 px-4 py-3">
                    <p className="text-xs font-medium text-muted-foreground">
                      Application reference
                    </p>
                    <p className="mt-1 break-all font-mono text-sm font-bold text-foreground">
                      {submittedApp.applicationId}
                    </p>
                  </div>
                )}
              </div>

              <div className="mt-4 flex flex-col gap-3 border-t border-border pt-5 sm:flex-row">
                <Link to="/applications" className="flex-1">
                  <Button variant="primary" className="w-full">
                    My applications
                  </Button>
                </Link>
                <Link to="/jobs" className="flex-1">
                  <Button variant="secondary" className="w-full">
                    Browse more jobs
                  </Button>
                </Link>
              </div>
            </Card>
          ) : (
            <Card className="space-y-6">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
                  Application form
                </p>
                <h2 className="mt-2 font-heading text-xl font-bold text-foreground">
                  Submit your resume
                </h2>
                <p className="mt-1 text-sm leading-6 text-muted-foreground">
                  Upload your resume and confirm your consent to continue.
                </p>
              </div>

              <div className="flex items-center gap-3 rounded-xl border border-border bg-muted/40 p-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-primary">
                  <svg
                    viewBox="0 0 24 24"
                    className="h-5 w-5"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    aria-hidden="true"
                  >
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
                    <path d="M14 2v6h6M8 13h8M8 17h8" />
                  </svg>
                </span>
                <div>
                  <p className="text-sm font-semibold text-foreground">
                    Resume document
                  </p>
                  <p className="text-xs text-muted-foreground">
                    PDF or DOCX format
                  </p>
                </div>
                <Badge variant="info" className="ml-auto">
                  Required
                </Badge>
              </div>

              <form onSubmit={handleSubmit} noValidate className="space-y-5">
                {submitError && (
                  <div
                    role="alert"
                    className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm font-medium text-destructive"
                  >
                    {submitError}
                  </div>
                )}

                <div className="space-y-2">
                  <label className="text-sm font-semibold text-foreground">
                    Upload your resume
                  </label>
                  <Dropzone
                    selectedFile={file}
                    error={fileError}
                    onFileSelect={(selected, err) => {
                      setFile(selected)
                      setFileError(err || '')
                    }}
                  />
                </div>

                <div className="rounded-xl border border-border bg-muted/30 p-4">
                  <label className="flex cursor-pointer items-start gap-3">
                    <input
                      type="checkbox"
                      checked={consent}
                      onChange={(e) => setConsent(e.target.checked)}
                      className="mt-1 h-4 w-4 shrink-0 rounded border-border text-primary focus:ring-primary"
                    />
                    <span className="text-sm leading-6 text-foreground">
                      I consent to local resume processing with personal identifiers
                      masked before advisory review by a human recruiter.
                    </span>
                  </label>

                  {consentError && (
                    <p role="alert" className="mt-2 text-xs font-medium text-destructive">
                      {consentError}
                    </p>
                  )}
                </div>

                <div className="space-y-3 border-t border-border pt-5">
                  <Button
                    type="submit"
                    variant="primary"
                    size="lg"
                    className="w-full"
                    disabled={submitting}
                  >
                    {submitting ? 'Submitting application...' : 'Submit application'}
                    {!submitting && <span aria-hidden="true">→</span>}
                  </Button>

                  <Link to="/jobs" className="block">
                    <Button type="button" variant="ghost" className="w-full">
                      Cancel and return to jobs
                    </Button>
                  </Link>
                </div>
              </form>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
