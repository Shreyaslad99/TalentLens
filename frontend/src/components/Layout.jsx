
import Nav from './Nav'

export default function Layout({ children }) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <Nav />

      <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-8 sm:px-6 lg:px-10 lg:py-10">
        {children}
      </main>

      <footer className="border-t border-border bg-card">
        <div className="mx-auto flex max-w-[1440px] flex-col gap-3 px-4 py-5 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-10">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary/10 text-[10px] font-bold text-primary">
              TL
            </span>
            <span>
              <span className="font-semibold text-foreground">TalentLens</span>
              {' '}— Privacy-first resume screening
            </span>
          </div>

          <span className="leading-relaxed">
            Scores support human review and never auto-reject candidates.
          </span>
        </div>
      </footer>
    </div>
  )
}
