
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { jobsApi } from '../api/client'
import { Button, Card, Input, Select, Spinner, Textarea } from '../components'

const ALLOWED_TRANSITIONS = {
  draft: ['draft', 'open'],
  open: ['open', 'closed'],
  closed: ['closed', 'open'],
}

export default function AdminJobFormPage() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()

  const [loading, setLoading] = useState(isEdit)
  const [title, setTitle] = useState('')
  const [location, setLocation] = useState('')
  const [publicSummary, setPublicSummary] = useState('')
  const [privateJd, setPrivateJd] = useState('')
  const [status, setStatus] = useState('draft')
  const [initialStatus, setInitialStatus] = useState('draft')
  const [skills, setSkills] = useState([])
  const [newSkillName, setNewSkillName] = useState('')
  const [newSkillMustHave, setNewSkillMustHave] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [suggesting, setSuggesting] = useState(false)

  useEffect(() => {
    if (!isEdit) return undefined
    let active = true
    queueMicrotask(() => {
      if (!active) return
      setLoading(true)
    jobsApi
      .getAdmin(id)
      .then((job) => {
        if (!active) return
        setTitle(job.title || '')
        setLocation(job.location || '')
        setPublicSummary(job.public_summary || '')
        setPrivateJd(job.private_jd || '')
        setStatus(job.status || 'draft')
        setInitialStatus(job.status || 'draft')
        setSkills(
          (job.skills || []).map((s) => ({
            skill_name: s.skill_name,
            must_have: Boolean(s.must_have),
          })),
        )
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load job.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    })

    return () => {
      active = false
    }
  }, [id, isEdit])

  const allowedStatuses = isEdit
    ? ALLOWED_TRANSITIONS[initialStatus] || [initialStatus]
    : ['draft', 'open']

  const addSkill = () => {
    const cleaned = newSkillName.trim().toLowerCase()
    if (!cleaned) return
    if (skills.some((s) => s.skill_name === cleaned)) {
      setError(`Skill "${cleaned}" is already in the list.`)
      return
    }
    setError('')
    setSkills((prev) => [...prev, { skill_name: cleaned, must_have: newSkillMustHave }])
    setNewSkillName('')
  }

  const toggleMustHave = (skillName) => {
    setSkills((prev) =>
      prev.map((s) => (s.skill_name === skillName ? { ...s, must_have: !s.must_have } : s)),
    )
  }

  const removeSkill = (skillName) => {
    setSkills((prev) => prev.filter((s) => s.skill_name !== skillName))
  }

  const handleSuggestSkills = async () => {
    if (!privateJd.trim()) {
      setError('Enter the private job description first to suggest skills.')
      return
    }
    setSuggesting(true)
    setError('')
    try {
      const res = await jobsApi.suggestSkills(privateJd)
      const suggestions = res?.suggestions || []
      setSkills((prev) => {
        const existing = new Set(prev.map((s) => s.skill_name))
        const merged = [...prev]
        suggestions.forEach((item) => {
          const name = String(item.skill_name || '').trim().toLowerCase()
          if (name && !existing.has(name)) {
            existing.add(name)
            merged.push({ skill_name: name, must_have: Boolean(item.must_have) })
          }
        })
        return merged
      })
    } catch (err) {
      setError(err.message || 'Could not suggest skills from JD.')
    } finally {
      setSuggesting(false)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    if (!title.trim() || !location.trim() || !publicSummary.trim() || !privateJd.trim()) {
      setError('Title, location, public summary, and private JD are all required.')
      return
    }
    setSaving(true)
    const payload = {
      title: title.trim(),
      location: location.trim(),
      public_summary: publicSummary.trim(),
      private_jd: privateJd.trim(),
      status,
      skills,
    }
    try {
      if (isEdit) {
        await jobsApi.update(id, payload)
      } else {
        await jobsApi.create(payload)
      }
      navigate('/admin')
    } catch (err) {
      setError(err.message || 'Failed to save job.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[45vh] items-center justify-center">
        <Spinner label="Loading job..." />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl space-y-7 pb-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm text-muted-foreground">
            <Link to="/admin" className="transition-colors hover:text-primary">
              Admin
            </Link>
            <span>/</span>
            <span>{isEdit ? 'Edit job' : 'New job'}</span>
          </div>
          <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
            {isEdit ? 'Edit Job' : 'Create a New Job'}
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
            Define the role, provide the job descriptions, and configure the skills used during candidate evaluation.
          </p>
        </div>
        <Link to="/admin">
          <Button variant="secondary" size="sm">
            <span aria-hidden="true">←</span>
            Back to jobs
          </Button>
        </Link>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive"
        >
          <span className="mt-0.5 font-bold" aria-hidden="true">!</span>
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-6">
        <Card
          title="Role details"
          subtitle="Start with the basic information candidates will use to identify this opportunity."
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <Input
              label="Job title"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Backend Python Engineer"
            />
            <Input
              label="Location"
              required
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Remote / Hybrid"
            />
          </div>

          <div className="mt-5">
            <Select
              label="Job status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              options={allowedStatuses.map((s) => ({ value: s, label: s }))}
            />
            <p className="mt-2 text-xs text-muted-foreground">
              Available status changes depend on the job's current status.
            </p>
          </div>
        </Card>

        <Card
          title="Job descriptions"
          subtitle="Keep the public-facing role summary separate from the private recruiter description."
        >
          <div className="space-y-5">
            <div>
              <Textarea
                label="Public Summary"
                required
                rows={4}
                value={publicSummary}
                onChange={(e) => setPublicSummary(e.target.value)}
                hint="Visible to candidates on the public Open Positions page."
              />
            </div>

            <div className="rounded-xl border border-amber-200/70 bg-amber-50/40 p-4">
              <div className="mb-3 flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-100 text-sm text-amber-800">
                  <span aria-hidden="true">🔒</span>
                </span>
                <div>
                  <p className="text-sm font-semibold text-foreground">
                    Private recruiter description
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Not visible to candidates
                  </p>
                </div>
              </div>
              <Textarea
                label="Private: candidates never see this"
                required
                rows={7}
                value={privateJd}
                onChange={(e) => setPrivateJd(e.target.value)}
                hint="Used only for recruiter-side semantic scoring and skill suggestions."
              />
            </div>
          </div>
        </Card>

        <Card
          title="Job skills"
          subtitle="Manage the skills associated with this role and identify which ones are essential."
          actions={
            <span className="rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
              {skills.length} {skills.length === 1 ? 'skill' : 'skills'}
            </span>
          }
        >
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-muted/30 p-4">
              <div>
                <p className="text-sm font-semibold text-foreground">Skill suggestions</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Generate suggestions from the private job description.
                </p>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={handleSuggestSkills}
                disabled={suggesting}
              >
                {suggesting ? (
                  <>
                    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-r-transparent" />
                    Suggesting...
                  </>
                ) : (
                  <>
                    <span aria-hidden="true">✦</span>
                    Suggest Skills from JD
                  </>
                )}
              </Button>
            </div>

            <div>
              <p className="mb-3 text-sm font-semibold text-foreground">Add a skill manually</p>
              <div className="flex flex-wrap items-end gap-3">
                <div className="min-w-[180px] flex-1">
                  <Input
                    label="Skill name"
                    value={newSkillName}
                    onChange={(e) => setNewSkillName(e.target.value)}
                    placeholder="e.g. python, postgres"
                  />
                </div>
                <label className="flex cursor-pointer items-center gap-2 pb-2.5 text-sm text-foreground">
                  <input
                    type="checkbox"
                    checked={newSkillMustHave}
                    onChange={(e) => setNewSkillMustHave(e.target.checked)}
                    className="h-4 w-4 rounded border-border accent-primary"
                  />
                  Must-have
                </label>
                <Button type="button" variant="primary" size="md" onClick={addSkill}>
                  <span aria-hidden="true">+</span>
                  Add skill
                </Button>
              </div>
            </div>

            <div className="border-t border-border pt-4">
              <div className="mb-3 flex items-center justify-between gap-3">
                <p className="text-sm font-semibold text-foreground">Added skills</p>
                <p className="text-xs text-muted-foreground">
                  Toggle must-have for each skill.
                </p>
              </div>

              {skills.length === 0 ? (
                <div className="rounded-xl border border-dashed border-border bg-muted/20 px-5 py-9 text-center">
                  <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-muted text-lg text-muted-foreground">
                    +
                  </div>
                  <p className="text-sm font-semibold text-foreground">No skills added yet</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Add a skill manually or use suggestions from the job description.
                  </p>
                </div>
              ) : (
                <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-card">
                  {skills.map((skill) => (
                    <li
                      key={skill.skill_name}
                      className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 transition-colors hover:bg-muted/30"
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-xs font-bold uppercase text-primary">
                          {skill.skill_name.slice(0, 1)}
                        </span>
                        <span className="break-all text-sm font-semibold text-foreground">
                          {skill.skill_name}
                        </span>
                      </div>
                      <div className="flex items-center gap-4">
                        <label className="flex cursor-pointer items-center gap-2 text-xs text-muted-foreground">
                          <input
                            type="checkbox"
                            checked={skill.must_have}
                            onChange={() => toggleMustHave(skill.skill_name)}
                            className="h-4 w-4 rounded border-border accent-primary"
                          />
                          Must-have
                        </label>
                        <button
                          type="button"
                          onClick={() => removeSkill(skill.skill_name)}
                          className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </Card>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-card p-4 shadow-sm">
          <p className="text-xs text-muted-foreground">
            {isEdit ? 'Your changes will be saved to this job.' : 'Review the details before creating the job.'}
          </p>
          <div className="flex flex-wrap gap-3">
            <Link to="/admin">
              <Button variant="ghost" disabled={saving}>
                Cancel
              </Button>
            </Link>
            <Button type="submit" variant="primary" disabled={saving}>
              {saving ? 'Saving...' : isEdit ? 'Save Changes' : 'Create Job'}
            </Button>
          </div>
        </div>
      </form>
    </div>
  )
}
