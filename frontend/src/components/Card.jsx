export default function Card({ children, className = '', title, subtitle, actions, ...props }) {
  return (
    <section
      className={`rounded-xl border border-border bg-card p-5 text-card-foreground shadow-sm ${className}`}
      {...props}
    >
      {(title || subtitle || actions) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && (
              <h2 className="font-heading text-lg font-semibold text-foreground">{title}</h2>
            )}
            {subtitle && (
              <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>
            )}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  )
}
