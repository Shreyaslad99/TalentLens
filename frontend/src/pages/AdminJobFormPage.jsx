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
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading job..." />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between gap-3">
        <h1 className="font-heading text-2xl font-bold text-foreground">
          {isEdit ? 'Edit Job' : 'New Job'}
        </h1>
        <Link to="/admin">
          <Button variant="ghost" size="sm">
            Back to jobs
          </Button>
        </Link>
      </div>

      <Card>
        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          {error && (
            <div
              role="alert"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm font-medium text-destructive"
            >
              {error}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Title"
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

          <Textarea
            label="Public Summary"
            required
            rows={3}
            value={publicSummary}
            onChange={(e) => setPublicSummary(e.target.value)}
            hint="Visible to candidates on the public Open Positions page."
          />

          <Textarea
            label="Private: candidates never see this"
            required
            rows={6}
            value={privateJd}
            onChange={(e) => setPrivateJd(e.target.value)}
            hint="Used only for recruiter-side semantic scoring and skill suggestions."
          />

          <Select
            label="Status"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            options={allowedStatuses.map((s) => ({ value: s, label: s }))}
          />

          {/* Skills editor */}
          <div className="space-y-3 rounded-lg border border-border bg-background p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-medium text-foreground">Job Skills</span>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={handleSuggestSkills}
                disabled={suggesting}
              >
                {suggesting ? 'Suggesting...' : 'Suggest Skills from JD'}
              </Button>
            </div>

            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-[180px] flex-1">
                <Input
                  label="Add skill"
                  value={newSkillName}
                  onChange={(e) => setNewSkillName(e.target.value)}
                  placeholder="e.g. python, postgres"
                />
              </div>
              <label className="flex items-center gap-2 pb-2 text-sm text-foreground cursor-pointer">
                <input
                  type="checkbox"
                  checked={newSkillMustHave}
                  onChange={(e) => setNewSkillMustHave(e.target.checked)}
                  className="h-4 w-4 rounded border-border"
                />
                <span>Must-have</span>
              </label>
              <Button type="button" variant="ghost" size="md" onClick={addSkill}>
                Add
              </Button>
            </div>

            {skills.length === 0 ? (
              <p className="text-xs text-muted-foreground">No skills added yet.</p>
            ) : (
              <ul className="divide-y divide-border rounded-md border border-border bg-card">
                {skills.map((skill) => (
                  <li
                    key={skill.skill_name}
                    className="flex items-center justify-between gap-3 px-3 py-2 text-sm"
                  >
                    <span className="font-medium text-foreground">{skill.skill_name}</span>
                    <div className="flex items-center gap-3">
                      <label className="flex items-center gap-1.5 text-xs text-muted-foreground cursor-pointer">
                        <input
                          type="checkbox"
                          checked={skill.must_have}
                          onChange={() => toggleMustHave(skill.skill_name)}
                          className="h-4 w-4 rounded border-border"
                        />
                        <span>Must-have</span>
                      </label>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => removeSkill(skill.skill_name)}
                      >
                        Remove
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex flex-wrap gap-3">
            <Button type="submit" variant="primary" disabled={saving}>
              {saving ? 'Saving...' : isEdit ? 'Save Changes' : 'Create Job'}
            </Button>
            <Link to="/admin">
              <Button variant="ghost">Cancel</Button>
            </Link>
          </div>
        </form>
      </Card>
    </div>
  )
}
