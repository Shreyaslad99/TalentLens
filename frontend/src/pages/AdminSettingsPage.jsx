
import { useEffect, useState } from 'react'
import { adminApi } from '../api/client'
import { Button, Card, Input, Select, Spinner, Textarea, Toast } from '../components'

export default function AdminSettingsPage() {
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')

  const [semanticWeight, setSemanticWeight] = useState('0.6')
  const [skillWeight, setSkillWeight] = useState('0.4')
  const [strongThreshold, setStrongThreshold] = useState('0.72')
  const [partialThreshold, setPartialThreshold] = useState('0.45')
  const [modelTier, setModelTier] = useState('light')
  const [retentionDays, setRetentionDays] = useState('180')
  const [lexiconJson, setLexiconJson] = useState('{}')

  useEffect(() => {
    let active = true
    setLoading(true)
    adminApi
      .getSettings()
      .then((cfg) => {
        if (!active || !cfg) return
        setSemanticWeight(String(cfg.semantic_weight ?? 0.6))
        setSkillWeight(String(cfg.skill_weight ?? 0.4))
        setStrongThreshold(String(cfg.strong_threshold ?? 0.72))
        setPartialThreshold(String(cfg.partial_threshold ?? 0.45))
        setModelTier(cfg.model_tier || 'light')
        setRetentionDays(String(cfg.retention_days ?? 180))
        setLexiconJson(JSON.stringify(cfg.skill_lexicon || {}, null, 2))
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load settings.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const handleSave = async (e) => {
    e.preventDefault()
    setError('')

    let parsedLexicon
    try {
      parsedLexicon = JSON.parse(lexiconJson)
      if (!parsedLexicon || typeof parsedLexicon !== 'object' || Array.isArray(parsedLexicon)) {
        throw new Error('Lexicon must be a JSON object mapping skill -> aliases array.')
      }
    } catch (err) {
      setError(`Invalid Skill Lexicon JSON: ${err.message}`)
      return
    }

    setSaving(true)
    try {
      await adminApi.updateSettings({
        semantic_weight: Number(semanticWeight),
        skill_weight: Number(skillWeight),
        strong_threshold: Number(strongThreshold),
        partial_threshold: Number(partialThreshold),
        model_tier: modelTier,
        retention_days: Number(retentionDays),
        skill_lexicon: parsedLexicon,
      })
      setToast('Settings saved successfully.')
    } catch (err) {
      setError(err.message || 'Failed to save settings.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[45vh] items-center justify-center">
        <Spinner label="Loading settings..." />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl space-y-7 pb-8">
      <div>
        <div className="mb-2 flex items-center gap-2 text-sm text-muted-foreground">
          <span>Admin</span>
          <span>/</span>
          <span>Settings</span>
        </div>
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground">
          Scoring &amp; Safety Settings
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
          Configure scoring weights, evaluation thresholds, model tier, data retention, and the skill lexicon.
        </p>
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

      <form onSubmit={handleSave} noValidate className="space-y-6">
        <Card
          title="Scoring configuration"
          subtitle="Control how semantic relevance and skill matching contribute to candidate evaluation."
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <Input
              label="Semantic Weight"
              type="number"
              step="0.05"
              value={semanticWeight}
              onChange={(e) => setSemanticWeight(e.target.value)}
            />
            <Input
              label="Skill Weight"
              type="number"
              step="0.05"
              value={skillWeight}
              onChange={(e) => setSkillWeight(e.target.value)}
            />
          </div>

          <div className="mt-5 rounded-xl border border-border bg-muted/30 p-4">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Current weight distribution
            </p>
            <div className="flex h-3 overflow-hidden rounded-full bg-muted">
              <div
                className="bg-primary transition-all duration-300"
                style={{
                  width: `${Math.max(0, Math.min(100, Number(semanticWeight) * 100 || 0))}%`,
                }}
              />
              <div
                className="bg-teal-500 transition-all duration-300"
                style={{
                  width: `${Math.max(0, Math.min(100, Number(skillWeight) * 100 || 0))}%`,
                }}
              />
            </div>
            <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground">
              <span className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-sm bg-primary" />
                Semantic: {semanticWeight}
              </span>
              <span className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-sm bg-teal-500" />
                Skills: {skillWeight}
              </span>
            </div>
          </div>
        </Card>

        <Card
          title="Evaluation thresholds"
          subtitle="Set the score boundaries used to classify candidate evaluation results."
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <Input
              label="Strong Threshold (0–1)"
              type="number"
              step="0.01"
              value={strongThreshold}
              onChange={(e) => setStrongThreshold(e.target.value)}
            />
            <Input
              label="Partial Threshold (0–1)"
              type="number"
              step="0.01"
              value={partialThreshold}
              onChange={(e) => setPartialThreshold(e.target.value)}
            />
          </div>
        </Card>

        <Card
          title="Model & retention"
          subtitle="Choose the active model tier and configure the retention period."
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <Select
              label="Active Model Tier"
              value={modelTier}
              onChange={(e) => setModelTier(e.target.value)}
              options={[
                { value: 'light', label: 'light (0.6B)' },
                { value: 'balanced', label: 'balanced (4B)' },
                { value: 'max', label: 'max (8B)' },
              ]}
            />
            <Input
              label="Retention Days"
              type="number"
              value={retentionDays}
              onChange={(e) => setRetentionDays(e.target.value)}
            />
          </div>
        </Card>

        <Card
          title="Skill lexicon"
          subtitle="Maintain the JSON mapping of skills to their recognized aliases."
        >
          <div className="mb-4 flex items-start gap-3 rounded-xl border border-blue-200/70 bg-blue-50/50 p-4">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-100 text-sm font-bold text-blue-700">
              {'{}'}
            </span>
            <div>
              <p className="text-sm font-semibold text-blue-900">JSON configuration</p>
              <p className="mt-1 text-xs leading-5 text-blue-800/80">
                Enter a valid JSON object mapping each skill to its aliases array. Invalid JSON will prevent saving.
              </p>
            </div>
          </div>

          <Textarea
            label="Skill Lexicon (JSON)"
            rows={12}
            value={lexiconJson}
            onChange={(e) => setLexiconJson(e.target.value)}
            className="font-mono text-xs leading-6"
          />
        </Card>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-card p-4 shadow-sm">
          <p className="text-xs text-muted-foreground">
            Changes are applied when you save the settings.
          </p>
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? 'Saving...' : 'Save Settings'}
          </Button>
        </div>
      </form>

      <Toast message={toast} onClose={() => setToast('')} />
    </div>
  )
}
