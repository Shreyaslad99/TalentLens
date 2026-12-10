const VARIANT_CLASSES = {
  primary:
    'bg-primary text-on-primary hover:opacity-90 border border-transparent',
  secondary:
    'bg-transparent text-primary border border-primary hover:bg-muted',
  accent:
    'bg-accent text-on-accent hover:opacity-90 border border-transparent',
  danger:
    'bg-destructive text-on-destructive hover:opacity-90 border border-transparent',
  ghost:
    'bg-transparent text-foreground hover:bg-muted border border-border',
}

const SIZE_CLASSES = {
  sm: 'px-3 py-1.5 text-xs',
  md: 'px-4 py-2 text-sm',
  lg: 'px-5 py-2.5 text-base',
}

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  type = 'button',
  disabled = false,
  className = '',
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors duration-150 cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary} ${SIZE_CLASSES[size] || SIZE_CLASSES.md} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}
