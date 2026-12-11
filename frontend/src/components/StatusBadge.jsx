
import Badge from './Badge'

const STATUS_MAP = {
  // Application statuses
  received: { variant: 'info', label: 'Received' },
  'under review': { variant: 'info', label: 'Under review' },
  shortlisted: { variant: 'success', label: 'Shortlisted' },
  interview: { variant: 'info', label: 'Interview' },
  offered: { variant: 'success', label: 'Offered' },
  hired: { variant: 'success', label: 'Hired' },
  'not selected': { variant: 'warning', label: 'Not selected' },
  rejected: { variant: 'danger', label: 'Rejected' },
  withdrawn: { variant: 'neutral', label: 'Withdrawn' },

  // Job statuses
  open: { variant: 'success', label: 'Open' },
  draft: { variant: 'warning', label: 'Draft' },
  closed: { variant: 'neutral', label: 'Closed' },

  // Analysis states
  done: { variant: 'success', label: 'Done' },
  pending: { variant: 'warning', label: 'Pending' },
  running: { variant: 'info', label: 'Running' },
  failed: { variant: 'danger', label: 'Failed' },
  unscheduled: { variant: 'neutral', label: 'Unscheduled' },
}

export default function StatusBadge({ status, className = '' }) {
  const key = String(status || '').trim().toLowerCase()

  const config = STATUS_MAP[key] || {
    variant: 'neutral',
    label: status || 'Unknown',
  }

  return (
    <Badge variant={config.variant} className={className}>
      {config.label}
    </Badge>
  )
}
