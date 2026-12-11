
export default function Card({
  children,
  className = '',
  title,
  subtitle,
  actions,
  ...props
}) {
  return (
    <section
      className={`rounded-2xl border border-border/80 bg-card p-6 text-card-foreground shadow-sm shadow-slate-900/[0.03] transition-shadow duration-200 hover:shadow-md hover:shadow-slate-900/[0.05] ${className}`}
      {...props}
    >
      {(title || subtitle || actions) && (
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && (
              <h2 className="font-heading text-lg font-bold tracking-tight text-foreground">
                {title}
              </h2>
            )}

            {subtitle && (
              <p className="mt-1.5 text-sm leading-6 text-muted-foreground">
                {subtitle}
              </p>
            )}
          </div>

          {actions && (
            <div className="flex items-center gap-2">
              {actions}
            </div>
          )}
        </div>
      )}

      {children}
    </section>
  )
}
