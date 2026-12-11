
const VARIANT_CLASSES = {
  primary:
    'bg-primary text-on-primary border border-transparent shadow-sm shadow-blue-900/10 hover:-translate-y-0.5 hover:shadow-lg hover:shadow-blue-900/15 hover:brightness-105',
  secondary:
    'bg-white text-primary border border-border shadow-sm hover:-translate-y-0.5 hover:border-primary/40 hover:bg-blue-50/60 hover:shadow-md',
  accent:
    'bg-accent text-on-accent border border-transparent shadow-sm hover:-translate-y-0.5 hover:shadow-md hover:brightness-105',
  danger:
    'bg-destructive text-on-destructive border border-transparent shadow-sm hover:-translate-y-0.5 hover:shadow-md hover:brightness-105',
  ghost:
    'bg-transparent text-foreground border border-transparent hover:bg-muted hover:border-border',
}

const SIZE_CLASSES = {
  sm: 'px-3.5 py-2 text-xs',
  md: 'px-4.5 py-2.5 text-sm',
  lg: 'px-6 py-3 text-base',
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
      className={`inline-flex items-center justify-center gap-2 rounded-xl font-semibold tracking-tight transition-all duration-200 ease-out active:translate-y-0 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none disabled:hover:translate-y-0 ${
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary
      } ${SIZE_CLASSES[size] || SIZE_CLASSES.md} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}
