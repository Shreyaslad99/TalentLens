
const VARIANT_CLASSES = {
  neutral: 'border-border bg-muted text-foreground',
  info: 'border-blue-200 bg-blue-50 text-blue-700',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  warning: 'border-amber-200 bg-amber-50 text-amber-700',
  danger: 'border-red-200 bg-red-50 text-red-700',
}

function DefaultBadgeIcon({ variant }) {
  const common = 'h-3.5 w-3.5'

  if (variant === 'success') {
    return (
      <svg
        className={common}
        viewBox="0 0 20 20"
        fill="currentColor"
        aria-hidden="true"
      >
        <path
          fillRule="evenodd"
          d="M16.704 5.29a1 1 0 0 1 .006 1.414l-7.2 7.2a1 1 0 0 1-1.414 0l-3.2-3.2A1 1 0 0 1 6.31 9.29l2.493 2.493 6.493-6.493a1 1 0 0 1 1.408 0Z"
          clipRule="evenodd"
        />
      </svg>
    )
  }

  if (variant === 'warning') {
    return (
      <svg
        className={common}
        viewBox="0 0 20 20"
        fill="currentColor"
        aria-hidden="true"
      >
        <path
          fillRule="evenodd"
          d="M9.401 2.927a1.75 1.75 0 0 1 3.198 0l6.02 13.09A1.75 1.75 0 0 1 17.02 18.5H2.98a1.75 1.75 0 0 1-1.599-2.483l6.02-13.09ZM10 7a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0v-3.5A.75.75 0 0 1 10 7Zm0 7.5a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z"
          clipRule="evenodd"
        />
      </svg>
    )
  }

  if (variant === 'danger') {
    return (
      <svg
        className={common}
        viewBox="0 0 20 20"
        fill="currentColor"
        aria-hidden="true"
      >
        <path
          fillRule="evenodd"
          d="M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16ZM7.293 7.293a1 1 0 0 1 1.414 0L10 8.586l1.293-1.293a1 1 0 1 1 1.414 1.414L11.414 10l1.293 1.293a1 1 0 0 1-1.414 1.414L10 11.414l-1.293 1.293a1 1 0 0 1-1.414-1.414L8.586 10 7.293 8.707a1 1 0 0 1 0-1.414Z"
          clipRule="evenodd"
        />
      </svg>
    )
  }

  if (variant === 'info') {
    return (
      <svg
        className={common}
        viewBox="0 0 20 20"
        fill="currentColor"
        aria-hidden="true"
      >
        <path
          fillRule="evenodd"
          d="M18 10A8 8 0 1 1 2 10a8 8 0 0 1 16 0ZM10 8a1 1 0 1 0 0-2 1 1 0 0 0 0 2Zm1 2a1 1 0 1 0-2 0v4a1 1 0 1 0 2 0v-4Z"
          clipRule="evenodd"
        />
      </svg>
    )
  }

  return null
}

export default function Badge({
  children,
  variant = 'neutral',
  icon = null,
  className = '',
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold tracking-wide ${
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.neutral
      } ${className}`}
    >
      {icon || <DefaultBadgeIcon variant={variant} />}
      {children}
    </span>
  )
}
