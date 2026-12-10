import { Link } from 'react-router-dom'
import { Button, Card } from '../components'

export default function NotFoundPage() {
  return (
    <div className="mx-auto max-w-lg py-8">
      <Card
        title="Page Not Found (404)"
        subtitle="The page you requested does not exist or has moved."
      >
        <Link to="/">
          <Button variant="primary">Return Home</Button>
        </Link>
      </Card>
    </div>
  )
}
