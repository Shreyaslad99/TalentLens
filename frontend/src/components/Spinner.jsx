
export default function Spinner({
  label = 'Loading...',
  size = 'md',
  className = '',
}) {
  const dim =
    size === 'sm'
      ? 'h-4 w-4'
      : size === 'lg'
        ? 'h-8 w-8'
        : 'h-6 w-6'

  return (
    <div
      role="status"
      aria-live="polite"
      className={`inline-flex items-center gap-3 rounded-xl text-sm font-medium text-muted-foreground ${className}`}
    >
      <span className="relative flex shrink-0 items-center justify-center">
        <svg
          className={`animate-spin text-primary ${dim}`}
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <circle
            className="opacity-20"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="3"
          />
          <path
            className="opacity-90"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
      </span>

      <span>{label}</span>
    </div>
  )
}
