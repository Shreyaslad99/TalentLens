
import { useEffect } from 'react'

export default function Toast({
  message,
  variant = 'info',
  onClose,
  duration = 4500,
}) {
  useEffect(() => {
    if (!message || !onClose || duration <= 0) return undefined

    const timer = setTimeout(onClose, duration)

    return () => clearTimeout(timer)
  }, [message, onClose, duration])

  if (!message) return null

  const styles =
    variant === 'error'
      ? 'border-destructive/30 bg-card text-foreground'
      : variant === 'success'
        ? 'border-emerald-200 bg-card text-foreground'
        : 'border-border bg-card text-foreground'

  const iconStyles =
    variant === 'error'
      ? 'bg-destructive/10 text-destructive'
      : variant === 'success'
        ? 'bg-emerald-50 text-emerald-600'
        : 'bg-primary/10 text-primary'

  return (
    <div
      role="status"
      aria-live="polite"
      className={`fixed bottom-5 right-5 z-50 flex w-[calc(100%-2.5rem)] max-w-sm items-start gap-3 rounded-2xl border px-4 py-4 shadow-xl shadow-slate-900/10 backdrop-blur-sm transition-all duration-200 sm:bottom-6 sm:right-6 ${styles}`}
    >
      <span
        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${iconStyles}`}
      >
        {variant === 'error' ? (
          <svg
            className="h-5 w-5"
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.293 7.293a1 1 0 011.414 0L10 8.586l.293-1.293a1 1 0 111.414 1.414L11.414 10l1.293 1.293a1 1 0 01-1.414 1.414L10 11.414l-1.293 1.293a1 1 0 01-1.414-1.414L8.586 10 7.293 8.707a1 1 0 010-1.414z"
              clipRule="evenodd"
            />
          </svg>
        ) : variant === 'success' ? (
          <svg
            className="h-5 w-5"
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M16.704 5.29a1 1 0 01.006 1.414l-7.2 7.2a1 1 0 01-1.414 0l-3.2-3.2A1 1 0 016.31 9.29l2.493 2.493 6.493-6.493a1 1 0 011.408 0z"
              clipRule="evenodd"
            />
          </svg>
        ) : (
          <svg
            className="h-5 w-5"
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M18 10A8 8 0 112 10a8 8 0 0116 0zM10 8a1 1 0 100-2 1 1 0 000 2zm1 2a1 1 0 10-2 0v4a1 1 0 002 0v-4z"
              clipRule="evenodd"
            />
          </svg>
        )}
      </span>

      <span className="min-w-0 flex-1 pt-1 text-sm font-medium leading-6">
        {message}
      </span>

      {onClose && (
        <button
          type="button"
          onClick={onClose}
          aria-label="Dismiss notification"
          className="flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          <svg
            className="h-4 w-4"
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
              clipRule="evenodd"
            />
          </svg>
        </button>
      )}
    </div>
  )
}
