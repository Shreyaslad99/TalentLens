import Badge from './Badge'
import { SCORE_BANDS, getScoreBand } from './scoreBands'

export default function ScoreGauge({ score = 0, label = 'Overall Match', showBands = true, className = '' }) {
  const clamped = Number.isFinite(Number(score)) ? Math.max(0, Math.min(100, Math.round(Number(score)))) : 0
  const band = getScoreBand(clamped)

  const radius = 54
  const circumference = Math.PI * radius
  const dashOffset = circumference - (clamped / 100) * circumference

  return (
    <div
      className={`flex flex-col items-center rounded-xl border border-border bg-card p-5 text-center ${className}`}
      aria-label={`${label}: ${clamped} out of 100 (${band.label})`}
    >
      <div className="relative h-28 w-44">
        <svg viewBox="0 0 140 80" className="h-full w-full overflow-visible" aria-hidden="true">
          {/* Background arc */}
          <path
            d="M 16 70 A 54 54 0 0 1 124 70"
            fill="none"
            stroke="var(--color-muted)"
            strokeWidth="12"
            strokeLinecap="round"
          />
          {/* Value arc */}
          <path
            d="M 16 70 A 54 54 0 0 1 124 70"
            fill="none"
            stroke={band.colorVar}
            strokeWidth="12"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
        </svg>
        <div className="absolute inset-x-0 bottom-1 flex flex-col items-center">
          <span className="font-mono text-2xl font-bold text-foreground">{clamped}%</span>
          <span className="text-xs font-medium text-muted-foreground">{label}</span>
        </div>
      </div>

      <div className="mt-2">
        <Badge variant={band.badgeVariant}>{band.label}</Badge>
      </div>

      {showBands && (
        <div className="mt-4 grid w-full grid-cols-4 gap-1.5 text-[11px] text-muted-foreground">
          {SCORE_BANDS.map((b) => (
            <div key={b.key} className="flex flex-col items-center gap-1">
              <span
                className="h-1.5 w-full rounded-full"
                style={{ backgroundColor: b.colorVar }}
                aria-hidden="true"
              />
              <span className={b.key === band.key ? 'font-semibold text-foreground' : ''}>
                {b.label}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
