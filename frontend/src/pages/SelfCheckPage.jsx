
import { useState } from 'react'
import { candidatesApi } from '../api/client'
import {
  Badge,
  Button,
  Card,
  Dropzone,
  ScoreGauge,
  Table,
  Textarea,
} from '../components'

const LABEL_BADGE_VARIANT = {
  strong: 'success',
  partial: 'warning',
  gap: 'danger',
}

export default function SelfCheckPage() {
  const [jdText, setJdText] = useState('')
  const [resumeFile, setResumeFile] = useState(null)
  const [fileError, setFileError] = useState('')
  const [resumeText, setResumeText] = useState('')
  const [consent, setConsent] = useState(false)
  const [formError, setFormError] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const handleJdFileUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return

    const text = await file.text()
    setJdText(text)
    e.target.value = ''
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setFormError('')

    if (!jdText.trim()) {
      setFormError('Please paste or upload your own job description.')
      return
    }

    if (!resumeFile && !resumeText.trim()) {
      setFormError('Please upload a PDF/DOCX resume or paste resume text.')
      return
    }

    if (!consent) {
      setFormError('Please confirm consent to run the private self-check.')
      return
    }

    setLoading(true)

    try {
      const data = await candidatesApi.selfCheck({
        jdText: jdText.trim(),
        consent,
        file: resumeFile,
        resumeText: resumeText.trim(),
      })

      setResult(data)
    } catch (err) {
      if (err?.status === 429) {
        setFormError(
          'You have reached the hourly limit. Please wait a while and try again later.',
        )
      } else {
        setFormError(err.message || 'Self-check failed. Please try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  const matchedSkills = result?.skill_breakdown?.matched_skills || []
  const missingSkills = result?.skill_breakdown?.missing_skills || []

  const requirementRows = (result?.requirement_evidence || []).map((ev, idx) => ({
    id: idx,
    requirement: ev.requirement,
    closestLine: ev.top_evidence?.[0]?.text || 'No close match found in resume',
    label: ev.label || 'gap',
  }))

  const reqColumns = [
    {
      key: 'requirement',
      header: 'Requirement',
      render: (row) => (
        <span className="font-semibold text-foreground">{row.requirement}</span>
      ),
    },
    {
      key: 'closestLine',
      header: 'Resume evidence',
      render: (row) => (
        <span className="text-sm leading-6 text-muted-foreground">
          {row.closestLine}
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

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border border-blue-100 bg-gradient-to-br from-blue-950 via-blue-900 to-indigo-800 px-6 py-9 text-white shadow-xl shadow-blue-950/10 sm:px-9 sm:py-11">
        <div className="pointer-events-none absolute -right-16 -top-20 h-64 w-64 rounded-full bg-teal-400/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-56 w-56 rounded-full bg-blue-400/20 blur-3xl" />

        <div className="relative z-10 max-w-2xl">
          <Badge variant="info" className="border-white/20 bg-white/10 text-blue-100">
            PRIVATE RESUME TOOL
          </Badge>

          <h1 className="mt-5 font-heading text-3xl font-extrabold tracking-tight sm:text-4xl">
            Understand your resume.
            <span className="block text-teal-300">Prepare with confidence.</span>
          </h1>

          <p className="mt-4 text-sm leading-7 text-blue-100 sm:text-base">
            Compare your resume against a job description of your choice.
            Discover relevant skills, identify gaps, and get suggestions to
            improve your application.
          </p>

          <div className="mt-7 flex flex-wrap gap-5 border-t border-white/15 pt-5 text-xs font-medium text-blue-100">
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-teal-300" />
              Private self-check
            </span>
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-teal-300" />
              Identifier masking
            </span>
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-teal-300" />
              Personal improvement insights
            </span>
          </div>
        </div>
      </section>

      <section className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <Card className="h-full">
          <div className="mb-6">
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
              Step 01
            </p>
            <h2 className="mt-2 font-heading text-xl font-bold text-foreground">
              Job description
            </h2>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">
              Paste the job description you want to compare your resume against.
            </p>
          </div>

          <div className="space-y-3">
            <Textarea
              label="Your job description"
              required
              rows={8}
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              placeholder="Paste the job description here..."
            />

            <div className="rounded-xl border border-dashed border-border bg-muted/30 p-4">
              <p className="text-xs font-semibold text-foreground">
                Prefer uploading a file?
              </p>
              <label className="mt-2 inline-flex cursor-pointer items-center gap-2 text-sm font-semibold text-primary hover:underline">
                <svg
                  viewBox="0 0 24 24"
                  className="h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  aria-hidden="true"
                >
                  <path d="M12 16V4m0 0L7 9m5-5 5 5M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" />
                </svg>
                Upload a .txt or .md file
                <input
                  type="file"
                  accept=".txt,.md,text/plain"
                  onChange={handleJdFileUpload}
                  className="sr-only"
                />
              </label>
            </div>
          </div>
        </Card>

        <Card className="h-full">
          <div className="mb-6">
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
              Step 02
            </p>
            <h2 className="mt-2 font-heading text-xl font-bold text-foreground">
              Your resume
            </h2>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">
              Upload your resume or paste its text below.
            </p>
          </div>

          <div className="space-y-5">
            <Dropzone
              selectedFile={resumeFile}
              error={fileError}
              onFileSelect={(selected, err) => {
                setResumeFile(selected)
                setFileError(err || '')
              }}
            />

            <div className="relative flex items-center gap-3">
              <div className="h-px flex-1 bg-border" />
              <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                OR
              </span>
              <div className="h-px flex-1 bg-border" />
            </div>

            <Textarea
              label="Paste resume text"
              rows={5}
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
              placeholder="Paste your plain resume text here..."
            />
          </div>
        </Card>
      </section>

      <Card>
        <div className="mb-5">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
            Step 03
          </p>
          <h2 className="mt-2 font-heading text-xl font-bold text-foreground">
            Review and run your self-check
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Confirm your consent before processing your information.
          </p>
        </div>

        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          <div className="rounded-xl border border-teal-100 bg-teal-50/60 p-4">
            <label className="flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                className="mt-1 h-4 w-4 shrink-0 rounded border-border text-primary focus:ring-primary"
              />
              <span className="text-sm leading-6 text-teal-950">
                I consent to local PII masking and software scoring for this private
                self-check.
              </span>
            </label>
          </div>

          {formError && (
            <div
              role="alert"
              className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm font-medium text-destructive"
            >
              {formError}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" variant="primary" size="lg" disabled={loading}>
              {loading ? 'Checking your resume...' : 'Check my resume'}
              {!loading && <span aria-hidden="true">→</span>}
            </Button>
            <span className="text-xs text-muted-foreground">
              Results are for personal guidance.
            </span>
          </div>
        </form>
      </Card>

      {result && (
        <section className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-accent">
                Your results
              </p>
              <h2 className="mt-2 font-heading text-2xl font-bold text-foreground">
                Resume analysis
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Review the insights below to identify possible improvements.
              </p>
            </div>

            <Badge variant="info">Private self-check results</Badge>
          </div>

          {result._mock && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
              Sample data — {result._mockLabel || 'Mock response'}
            </div>
          )}

          <div className="grid gap-5 md:grid-cols-3">
            <div className="flex items-center justify-center rounded-2xl border border-border bg-card p-5 shadow-sm">
              <ScoreGauge score={result.overall_score} label="Overall Match" />
            </div>

            <Card title="Skills breakdown" className="md:col-span-2">
              <div className="space-y-6">
                <div>
                  <div className="flex items-center justify-between gap-3">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      Matched skills
                    </h3>
                    <Badge variant="success">{matchedSkills.length} matched</Badge>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-2">
                    {matchedSkills.length > 0 ? (
                      matchedSkills.map((skill) => (
                        <Badge key={skill} variant="success">
                          {skill}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-sm text-muted-foreground">
                        No matched skills found.
                      </span>
                    )}
                  </div>
                </div>

                <div className="border-t border-border pt-5">
                  <div className="flex items-center justify-between gap-3">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      Missing skills
                    </h3>
                    <Badge variant="danger">{missingSkills.length} identified</Badge>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-2">
                    {missingSkills.length > 0 ? (
                      missingSkills.map((skill) => (
                        <Badge key={skill} variant="danger">
                          {skill}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-sm text-muted-foreground">
                        No missing skills detected.
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </Card>
          </div>

          <Card
            title="Requirement evidence"
            subtitle="See how the available resume text relates to each job requirement."
          >
            <Table
              columns={reqColumns}
              rows={requirementRows}
              rowKey="id"
              emptyMessage="No requirements extracted from the job description."
            />
          </Card>

          <Card
            title="Improvement suggestions"
            subtitle="Ideas to help strengthen your resume for this role."
          >
            {(result.improvement_tips || []).length > 0 ? (
              <div className="space-y-3">
                {(result.improvement_tips || []).map((tip, idx) => (
                  <div
                    key={idx}
                    className="flex items-start gap-3 rounded-xl border border-border bg-muted/30 p-4"
                  >
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-xs font-bold text-primary">
                      {idx + 1}
                    </span>
                    <p className="text-sm leading-6 text-foreground">{tip}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                No improvement suggestions are available.
              </p>
            )}
          </Card>

          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-5">
            <div className="flex items-start gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-amber-700 shadow-sm">
                <svg
                  viewBox="0 0 24 24"
                  className="h-5 w-5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  aria-hidden="true"
                >
                  <circle cx="12" cy="12" r="9" />
                  <path d="M12 11v5M12 7h.01" />
                </svg>
              </span>
              <div>
                <h3 className="text-sm font-bold text-amber-950">
                  A helpful guide, not a hiring decision
                </h3>
                <p className="mt-1 text-sm leading-6 text-amber-900/80">
                  Your self-check results are advisory. A match score does not
                  guarantee an interview or determine your suitability for a role.
                </p>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
