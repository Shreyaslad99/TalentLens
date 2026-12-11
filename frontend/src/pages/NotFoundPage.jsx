
import { Link } from 'react-router-dom'
import { Button, Card } from '../components'

export default function NotFoundPage() {
  return (
    <div className="mx-auto flex min-h-[65vh] max-w-xl items-center justify-center py-12">
      <Card className="w-full overflow-hidden text-center">
        <div className="mx-auto mb-5 flex h-20 w-20 items-center justify-center rounded-3xl bg-primary/10">
          <span className="font-heading text-3xl font-extrabold tracking-tight text-primary">
            404
          </span>
        </div>

        <p className="mb-2 text-xs font-bold uppercase tracking-[0.2em] text-primary">
          Page not found
        </p>

        <h1 className="font-heading text-2xl font-bold tracking-tight text-foreground">
          Looks like you're lost!
        </h1>

        <p className="mx-auto mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
          The page you requested does not exist or may have moved. Let's get you back to TalentLens.
        </p>

        <div className="mt-7 flex justify-center">
          <Link to="/">
            <Button variant="primary" size="lg">
              <span aria-hidden="true">←</span>
              Return Home
            </Button>
          </Link>
        </div>

        <div className="mt-7 border-t border-border pt-4">
          <p className="text-xs text-muted-foreground">
            TalentLens · Smarter hiring, better decisions.
          </p>
        </div>
      </Card>
    </div>
  )
}
