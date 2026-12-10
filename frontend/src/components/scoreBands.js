export const SCORE_BANDS = [
  {
    key: 'weak',
    label: 'Weak',
    min: 0,
    max: 39.99,
    colorVar: 'var(--color-band-gap)',
    badgeVariant: 'danger',
    description: 'Low alignment with the job requirements.',
  },
  {
    key: 'fair',
    label: 'Fair',
    min: 40,
    max: 59.99,
    colorVar: 'var(--color-band-partial)',
    badgeVariant: 'warning',
    description: 'Moderate alignment; several key areas need stronger evidence.',
  },
  {
    key: 'good',
    label: 'Good',
    min: 60,
    max: 79.99,
    colorVar: 'var(--color-secondary)',
    badgeVariant: 'info',
    description: 'Solid alignment across most job requirements.',
  },
  {
    key: 'strong',
    label: 'Strong',
    min: 80,
    max: 100,
    colorVar: 'var(--color-band-strong)',
    badgeVariant: 'success',
    description: 'High alignment with strong requirement evidence.',
  },
]

export function getScoreBand(score) {
  const numeric = Number.isFinite(Number(score)) ? Math.max(0, Math.min(100, Number(score))) : 0
  if (numeric < 40) return SCORE_BANDS[0]
  if (numeric < 60) return SCORE_BANDS[1]
  if (numeric < 80) return SCORE_BANDS[2]
  return SCORE_BANDS[3]
}
