import { Card } from '../components'

export default function PlaceholderPage({ title, description, badgeText = 'Coming in next task' }) {
  return (
    <Card title={title} subtitle={description}>
      <p className="text-sm text-muted-foreground">{badgeText}</p>
    </Card>
  )
}
