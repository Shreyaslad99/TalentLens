const VARIANT_CLASSES = {
  neutral: 'border-border bg-muted text-foreground',
  info: 'border-secondary/30 bg-secondary/10 text-secondary',
  success: 'border-band-strong/30 bg-band-strong/10 text-band-strong',
  warning: 'border-band-partial/30 bg-band-partial/10 text-band-partial',
  danger: 'border-destructive/30 bg-destructive/10 text-destructive',
}

function DefaultBadgeIcon({ variant }) {
  if (variant === 'success') {
    return (
      <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path
          fillRule="evenodd"
          d="M16.704 5.29a1 1 0 010 1.42l-7.5 7.5a1 1 0 01-1.414 0l-3.5-3.5a1 1 0 011.414-1.42L8.5 12.086l6.793-6.796a1 1 0 011.411 0z"
          clipRule="evenodd"
        />
      </svg>
    )
  }
  if (variant === 'warning') {
    return (
      <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path
          fillRule="evenodd"
          d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495zM10 6a.75.75 0 01.75.75v3.5a.75.75 0 01-1.5 0v-3.5A.75.75 0 0110 6zm0 9a1 1 0 100-2 1 1 0 000 2z"
          clipRule="evenodd"
        />
      </svg>
    )
  }
  if (variant === 'danger') {
    return (
      <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path
          fillRule="evenodd"
          d="M10 18a8 8 0 100-16 8 8 0 000 16zm2.28-10.72a.75.75 0 00-1.06-1.06L10 8.94 8.78 7.72a.75.75 0 00-1.06 1.06L8.94 10l-1.22 1.22a.75.75 0 101.06 1.06L10 11.06l1.22 1.22a.75.75 0 101.06-1.06L11.06 10l1.22-1.22z"
          clipRule="evenodd"
        />
      </svg>
    )
  }
  if (variant === 'info') {
    return (
      <svg className="h-3.5 w-3.5 shrink-0" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path
          fillRule="evenodd"
          d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a.75.75 0 000 1.5h.253a.25.25 0 01.244.304l-.459 2.066A1.75 1.75 0 0010.747 15H11a.75.75 0 000-1.5h-.253a.25.25 0 01-.244-.304l.459-2.066A1.75 1.75 0 009.253 9H9z"
          clipRule="evenodd"
        />
      </svg>
    )
  }
  return (
    <svg className="h-3 w-3 shrink-0" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
      <circle cx="10" cy="10" r="4" />
    </svg>
  )
}

export default function Badge({ children, variant = 'neutral', icon = null, className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${VARIANT_CLASSES[variant] || VARIANT_CLASSES.neutral} ${className}`}
    >
      {icon || <DefaultBadgeIcon variant={variant} />}
      <span>{children}</span>
    </span>
  )
}
