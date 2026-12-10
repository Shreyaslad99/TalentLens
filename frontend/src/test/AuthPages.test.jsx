import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { authApi } from '../api/client'
import { AuthProvider } from '../auth/AuthContext'
import LoginPage from '../pages/LoginPage'
import RegisterPage from '../pages/RegisterPage'

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    authApi: {
      ...actual.authApi,
      login: vi.fn(),
      register: vi.fn(),
    },
  }
})

describe('RegisterPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('has no role selector and blocks submit without consent', async () => {
    render(
      <AuthProvider initialUser={null}>
        <MemoryRouter initialEntries={['/register']}>
          <Routes>
            <Route path="/register" element={<RegisterPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    expect(screen.queryByLabelText(/role/i)).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument()

    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'alice@example.com' } })
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'Password123' } })
    fireEvent.click(screen.getByRole('button', { name: /create candidate account/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/must consent/i)
    expect(authApi.register).not.toHaveBeenCalled()
  })
})

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('displays API error message when login fails', async () => {
    authApi.login.mockRejectedValueOnce(new Error('Invalid credentials'))

    render(
      <AuthProvider initialUser={null}>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    fireEvent.change(screen.getByLabelText(/email or admin identifier/i), {
      target: { value: 'alice@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: 'wrongpass' },
    })
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid credentials')
  })

  it('redirects candidates to /jobs and admins to /admin after login', async () => {
    authApi.login.mockResolvedValueOnce({ id: 2, email: 'cand@example.com', role: 'candidate' })

    const { unmount } = render(
      <AuthProvider initialUser={null}>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/jobs" element={<div>Jobs Destination</div>} />
            <Route path="/admin" element={<div>Admin Destination</div>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    fireEvent.change(screen.getByLabelText(/email or admin identifier/i), {
      target: { value: 'cand@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: 'CandPass123' },
    })
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(screen.getByText('Jobs Destination')).toBeInTheDocument()
    })
    unmount()

    authApi.login.mockResolvedValueOnce({ id: 1, email: 'admin123', role: 'admin' })
    render(
      <AuthProvider initialUser={null}>
        <MemoryRouter initialEntries={['/login']}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/jobs" element={<div>Jobs Destination</div>} />
            <Route path="/admin" element={<div>Admin Destination</div>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    )

    fireEvent.change(screen.getByLabelText(/email or admin identifier/i), {
      target: { value: 'admin123' },
    })
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: 'admin123' },
    })
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(screen.getByText('Admin Destination')).toBeInTheDocument()
    })
  })
})
