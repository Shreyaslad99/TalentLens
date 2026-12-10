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
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading settings..." />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold text-foreground">
          Scoring &amp; Safety Settings
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Configure skill lexicon, scoring weights, thresholds, and active model tier.
        </p>
      </div>

      <Card>
        <form onSubmit={handleSave} noValidate className="space-y-5">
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

          <Textarea
            label="Skill Lexicon (JSON)"
            rows={10}
            value={lexiconJson}
            onChange={(e) => setLexiconJson(e.target.value)}
            className="font-mono text-xs"
          />

          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? 'Saving...' : 'Save Settings'}
          </Button>
        </form>
      </Card>

      <Toast message={toast} onClose={() => setToast('')} />
    </div>
  )
}
