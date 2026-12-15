import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, applicationsApi, candidatesApi, jobsApi } from '../api/client'
import { AuthProvider } from '../auth/AuthContext'
import ApplyPage from '../pages/ApplyPage'
import MyApplicationsPage from '../pages/MyApplicationsPage'
import SelfCheckPage from '../pages/SelfCheckPage'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    jobsApi: {
      ...actual.jobsApi,
      getPublic: vi.fn(),
    },
    applicationsApi: {
      ...actual.applicationsApi,
      apply: vi.fn(),
      myApplications: vi.fn(),
    },
    candidatesApi: {
      ...actual.candidatesApi,
      selfCheck: vi.fn(),
    },
  }
})

const candidateUser = { id: 10, email: 'cand@example.com', role: 'candidate' }

describe('Candidate privacy guarantees', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('ApplyPage renders no score or analysis fields even if API returns extra fields', async () => {
    jobsApi.getPublic.mockResolvedValueOnce({
      id: 1,
      title: 'Backend Engineer',
      location: 'Remote',
      public_summary: 'Build REST APIs.',
      skills: ['python', 'fastapi'],
      private_jd: 'SECRET_PRIVATE_JD_SHOULD_NOT_SHOW',
    })
    applicationsApi.apply.mockResolvedValueOnce({
      application_id: 55,
      status: 'Received',
      overall_score: 92,
      semantic_score: 88,
      skill_coverage: 75,
      rank: 1,
      flags: [{ code: 'skill_stuffing', reason: 'SECRET_FLAG_REASON' }],
    })

    const { container } = render(
      <AuthProvider initialUser={candidateUser}>
        <MemoryRouter initialEntries={['/apply/1']}>
          <Routes>
            <Route path="/apply/:jobId" element={<ApplyPage />} />
            <Route path="/applications" element={<div>My Applications Page</div>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    expect(await screen.findByText('Backend Engineer')).toBeInTheDocument()
    expect(screen.queryByText(/SECRET_PRIVATE_JD_SHOULD_NOT_SHOW/)).not.toBeInTheDocument()

    const fileInput = container.querySelector('input[type="file"]')
    const pdfFile = new File(['%PDF-1.4 resume'], 'resume.pdf', { type: 'application/pdf' })
    fireEvent.change(fileInput, { target: { files: [pdfFile] } })
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: /^submit application$/i }))

    expect(await screen.findByText(/^application received!?$/i)).toBeInTheDocument()
    expect(screen.queryByText(/92/)).not.toBeInTheDocument()
    expect(screen.queryByText(/88/)).not.toBeInTheDocument()
    expect(screen.queryByText(/SECRET_FLAG_REASON/)).not.toBeInTheDocument()
  })

  it('MyApplicationsPage renders no score or analysis fields even if API returns extra fields', async () => {
    applicationsApi.myApplications.mockResolvedValueOnce([
      {
        job_title: 'Backend Engineer',
        status: 'Shortlisted',
        last_change: '2026-12-01T10:00:00Z',
        overall_score: 94,
        semantic_score: 90,
        skill_coverage: 100,
        rank: 1,
        flags: [{ code: 'hidden_or_white_text', reason: 'SECRET_ANALYSIS' }],
      },
    ])

    render(
      <AuthProvider initialUser={candidateUser}>
        <MemoryRouter initialEntries={['/applications']}>
          <Routes>
            <Route path="/applications" element={<MyApplicationsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    expect(await screen.findByText('Backend Engineer')).toBeInTheDocument()
    expect(screen.getByText('Shortlisted')).toBeInTheDocument()
    expect(screen.queryByText(/94/)).not.toBeInTheDocument()
    expect(screen.queryByText(/90/)).not.toBeInTheDocument()
    expect(screen.queryByText(/SECRET_ANALYSIS/)).not.toBeInTheDocument()
  })
})

describe('SelfCheckPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows friendly hourly limit message on HTTP 429', async () => {
    candidatesApi.selfCheck.mockRejectedValueOnce(
      new ApiError('Self-check limit exceeded (10 per hour).', 429),
    )

    render(
      <AuthProvider initialUser={candidateUser}>
        <MemoryRouter initialEntries={['/self-check']}>
          <Routes>
            <Route path="/self-check" element={<SelfCheckPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    fireEvent.change(screen.getByLabelText(/your job description/i), {
      target: { value: 'Build FastAPI services with Python and PostgreSQL.' },
    })
    fireEvent.change(screen.getByLabelText(/paste resume text/i), {
      target: { value: 'Experienced Python and FastAPI developer.' },
    })
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: /check my resume/i }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/you have reached the hourly limit/i)
    })
  })
})
