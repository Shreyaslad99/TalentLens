
import { useId, useState } from 'react'

export default function Accordion({
  title,
  children,
  defaultOpen = false,
  className = '',
}) {
  const [open, setOpen] = useState(defaultOpen)
  const panelId = useId()
  const buttonId = useId()

  return (
    <div
      className={`overflow-hidden rounded-2xl border border-border/80 bg-card shadow-sm shadow-slate-900/[0.03] transition-all duration-200 ${
        open ? 'shadow-md shadow-slate-900/[0.05]' : ''
      } ${className}`}
    >
      <h3>
        <button
          id={buttonId}
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((prev) => !prev)}
          className="flex w-full cursor-pointer items-center justify-between gap-4 px-5 py-4 text-left text-sm font-semibold tracking-tight text-foreground transition-colors duration-200 hover:bg-muted/50 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring sm:px-6"
        >
          <span>{title}</span>

          <span
            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-border bg-background text-muted-foreground transition-all duration-200 ${
              open
                ? 'rotate-180 border-primary/20 bg-primary/5 text-primary'
                : 'rotate-0'
            }`}
          >
            <svg
              className="h-4 w-4"
              viewBox="0 0 20 20"
              fill="currentColor"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z"
                clipRule="evenodd"
              />
            </svg>
          </span>
        </button>
      </h3>

      {open && (
        <div
          id={panelId}
          role="region"
          aria-labelledby={buttonId}
          className="border-t border-border/80 bg-background/50 px-5 py-5 text-sm leading-6 text-foreground sm:px-6"
        >
          {children}
        </div>
      )}
    </div>
  )
}
