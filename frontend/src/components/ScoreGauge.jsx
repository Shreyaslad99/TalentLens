
import Badge from './Badge'
import { SCORE_BANDS, getScoreBand } from './scoreBands'

export default function ScoreGauge({
  score = 0,
  label = 'Overall Match',
  showBands = true,
  className = '',
}) {
  const clamped = Number.isFinite(Number(score))
    ? Math.max(0, Math.min(100, Math.round(Number(score))))
    : 0

  const band = getScoreBand(clamped)

  const radius = 54
  const circumference = Math.PI * radius
  const dashOffset = circumference - (clamped / 100) * circumference

  return (
    <div
      className={`flex flex-col items-center rounded-2xl border border-border/80 bg-card p-6 text-center shadow-sm shadow-slate-900/[0.03] transition-shadow duration-200 hover:shadow-md hover:shadow-slate-900/[0.05] ${className}`}
      aria-label={`${label}: ${clamped} out of 100 (${band.label})`}
    >
      <div className="mb-1 w-full">
        <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          {label}
        </p>
      </div>

      <div className="relative h-32 w-48 max-w-full">
        <svg
          viewBox="0 0 140 80"
          className="h-full w-full overflow-visible"
          aria-hidden="true"
        >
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
            className="transition-all duration-700 ease-out"
          />
        </svg>

        <div className="absolute inset-x-0 bottom-1 flex flex-col items-center">
          <span className="font-mono text-3xl font-bold tracking-tight text-foreground">
            {clamped}%
          </span>
          <span className="mt-0.5 text-[11px] font-medium text-muted-foreground">
            Match score
          </span>
        </div>
      </div>

      <div className="mt-3">
        <Badge variant={band.badgeVariant}>
          {band.label}
        </Badge>
      </div>

      {showBands && (
        <div className="mt-6 w-full border-t border-border/70 pt-4">
          <p className="mb-3 text-left text-[10px] font-bold uppercase tracking-[0.12em] text-muted-foreground">
            Score ranges
          </p>

          <div className="grid w-full grid-cols-4 gap-2 text-[10px] text-muted-foreground sm:text-[11px]">
            {SCORE_BANDS.map((b) => (
              <div
                key={b.key}
                className={`flex min-w-0 flex-col items-center gap-2 rounded-lg px-1.5 py-2 transition-colors ${
                  b.key === band.key
                    ? 'bg-muted/70 text-foreground'
                    : ''
                }`}
              >
                <span
                  className="h-1.5 w-full rounded-full"
                  style={{ backgroundColor: b.colorVar }}
                  aria-hidden="true"
                />

                <span
                  className={`text-center leading-tight ${
                    b.key === band.key
                      ? 'font-bold text-foreground'
                      : 'font-medium'
                  }`}
                >
                  {b.label}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
