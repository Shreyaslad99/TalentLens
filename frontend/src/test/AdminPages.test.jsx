import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { adminApi } from '../api/client'
import { AuthProvider } from '../auth/AuthContext'
import { AppRoutes } from '../App'
import AdminApplicantsPage from '../pages/AdminApplicantsPage'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    adminApi: {
      ...actual.adminApi,
      getRanked: vi.fn(),
      analyzeJob: vi.fn(),
    },
    applicationsApi: {
      ...actual.applicationsApi,
      updateStatus: vi.fn(),
    },
  }
})

describe('AdminApplicantsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows the decision support note and supports sorting and filtering', async () => {
    adminApi.getRanked
      .mockResolvedValueOnce({
        job_id: 1,
        job_title: 'Backend Python Engineer',
        total: 2,
        items: [
          {
            application_id: 11,
            candidate_email: 'alice@example.com',
            rank: 1,
            overall_score: 86,
            must_have_ratio: '3/3',
            flags: [],
            analysis_state: 'done',
            status: 'Received',
          },
          {
            application_id: 12,
            candidate_email: 'bob@example.com',
            rank: 2,
            overall_score: 54,
            must_have_ratio: '1/3',
            flags: [{ code: 'missing_must_have_skills', severity: 'warning' }],
            analysis_state: 'done',
            status: 'Under review',
          },
        ],
      })
      .mockResolvedValue({
        job_id: 1,
        job_title: 'Backend Python Engineer',
        total: 1,
        items: [
          {
            application_id: 11,
            candidate_email: 'alice@example.com',
            rank: 1,
            overall_score: 86,
            must_have_ratio: '3/3',
            flags: [],
            analysis_state: 'done',
            status: 'Received',
          },
        ],
      })

    render(
      <AuthProvider initialUser={{ id: 1, email: 'admin123', role: 'admin' }}>
        <MemoryRouter initialEntries={['/admin/jobs/1/applicants']}>
          <Routes>
            <Route path="/admin/jobs/:id/applicants" element={<AdminApplicantsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    expect(await screen.findByText('alice@example.com')).toBeInTheDocument()
    expect(screen.getByText(/scores support, not replace, your decision\./i)).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText(/sort by/i), {
      target: { value: 'skill_coverage' },
    })
    fireEvent.change(screen.getByLabelText(/^status$/i), {
      target: { value: 'Received' },
    })

    await waitFor(() => {
      const lastCall = adminApi.getRanked.mock.calls.at(-1)
      expect(lastCall[0]).toBe('1')
      expect(lastCall[1]).toMatchObject({
        sort_by: 'skill_coverage',
        status: 'Received',
      })
    })
  })
})

describe('Admin route protection', () => {
  it('blocks a candidate user from seeing /admin routes', () => {
    render(
      <AuthProvider initialUser={{ id: 2, email: 'cand@example.com', role: 'candidate' }}>
        <MemoryRouter initialEntries={['/admin']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>,
    )

    expect(screen.getByText(/^access restricted$/i)).toBeInTheDocument()
    expect(screen.queryByText('Company Jobs')).not.toBeInTheDocument()
  })
})
