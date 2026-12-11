
import { Card } from '../components'

export default function PlaceholderPage({
  title,
  description,
  badgeText = 'Coming in next task',
}) {
  return (
    <div className="mx-auto flex min-h-[55vh] max-w-3xl items-center justify-center py-10">
      <Card className="w-full overflow-hidden text-center">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10">
          <svg
            className="h-8 w-8 text-primary"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <rect x="3" y="4" width="18" height="16" rx="2" />
            <path d="M8 9h8M8 13h5M8 17h3" />
          </svg>
        </div>

        <span className="inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
          {badgeText}
        </span>

        <h1 className="mt-5 font-heading text-2xl font-bold tracking-tight text-foreground">
          {title}
        </h1>

        <p className="mx-auto mt-3 max-w-lg text-sm leading-6 text-muted-foreground">
          {description}
        </p>

        <div className="mt-7 border-t border-border pt-5">
          <p className="text-xs font-medium text-muted-foreground">
            TalentLens · Smarter hiring, better decisions.
          </p>
        </div>
      </Card>
    </div>
  )
}
