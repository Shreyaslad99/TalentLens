import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import ScoreGauge from '../components/ScoreGauge'

describe('ScoreGauge', () => {
  it('shows Weak band for scores below 40', () => {
    render(<ScoreGauge score={25} showBands={false} />)
    expect(screen.getByText('25%')).toBeInTheDocument()
    expect(screen.getByText('Weak')).toBeInTheDocument()
  })

  it('shows Fair band for scores 40-59', () => {
    render(<ScoreGauge score={52} showBands={false} />)
    expect(screen.getByText('52%')).toBeInTheDocument()
    expect(screen.getByText('Fair')).toBeInTheDocument()
  })

  it('shows Good band for scores 60-79', () => {
    render(<ScoreGauge score={72} showBands={false} />)
    expect(screen.getByText('72%')).toBeInTheDocument()
    expect(screen.getByText('Good')).toBeInTheDocument()
  })

  it('shows Strong band for scores 80 and above', () => {
    render(<ScoreGauge score={91} showBands={false} />)
    expect(screen.getByText('91%')).toBeInTheDocument()
    expect(screen.getByText('Strong')).toBeInTheDocument()
  })
})
