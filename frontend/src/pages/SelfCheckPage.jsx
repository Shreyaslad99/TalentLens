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
    { key: 'requirement', header: 'Requirement' },
    { key: 'closestLine', header: 'Closest Resume Line' },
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
    <div className="space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold text-foreground">
          Private Resume Self-Check
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Test your resume against your own job description. Personal identifiers are masked before
          scoring, and results are never stored in company job pipelines.
        </p>
      </div>

      <Card title="Check Your Resume">
        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          {formError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive"
            >
              {formError}
            </div>
          )}

          <div className="space-y-2">
            <Textarea
              label="Your Job Description"
              required
              rows={5}
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              placeholder="Paste the job description you want to check against..."
            />
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <label className="cursor-pointer underline hover:text-foreground">
                Or load JD from a .txt file
                <input
                  type="file"
                  accept=".txt,.md,text/plain"
                  onChange={handleJdFileUpload}
                  className="sr-only"
                />
              </label>
            </div>
          </div>

          <Dropzone
            selectedFile={resumeFile}
            error={fileError}
            onFileSelect={(selected, err) => {
              setResumeFile(selected)
              setFileError(err || '')
            }}
          />

          <Textarea
            label="Or Paste Resume Text"
            rows={4}
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            placeholder="Paste plain resume text if you prefer not to upload a file..."
          />

          <label className="flex items-start gap-2.5 text-sm text-foreground cursor-pointer">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-border text-primary"
            />
            <span>
              I consent to local PII masking and software scoring for this private self-check.
            </span>
          </label>

          <Button type="submit" variant="primary" disabled={loading}>
            {loading ? 'Checking resume...' : 'Check my resume'}
          </Button>
        </form>
      </Card>

      {result && (
        <div className="space-y-6">
          {result._mock && (
            <div className="rounded-md border border-band-partial/40 bg-card px-4 py-2 text-xs font-medium text-foreground">
              sample data â€” {result._mockLabel || 'Mock response'}
            </div>
          )}

          <div className="grid gap-6 md:grid-cols-3">
            <ScoreGauge score={result.overall_score} label="Overall Match" />

            <Card title="Skills Breakdown" className="md:col-span-2">
              <div className="space-y-4">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Matched skills
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {matchedSkills.length > 0 ? (
                      matchedSkills.map((s) => (
                        <Badge key={s} variant="success">
                          {s}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">No matched skills found.</span>
                    )}
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Missing skills
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {missingSkills.length > 0 ? (
                      missingSkills.map((s) => (
                        <Badge key={s} variant="danger">
                          {s}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">No missing skills detected.</span>
                    )}
                  </div>
                </div>
              </div>
            </Card>
          </div>

          <Card title="Requirement Evidence">
            <Table
              columns={reqColumns}
              rows={requirementRows}
              rowKey="id"
              emptyMessage="No requirements extracted from the job description."
            />
          </Card>

          <Card title="Improvement Suggestions">
            <ul className="list-disc space-y-2 pl-5 text-sm text-foreground">
              {(result.improvement_tips || []).map((tip, idx) => (
                <li key={idx}>{tip}</li>
              ))}
            </ul>
          </Card>
        </div>
      )}
    </div>
  )
}
