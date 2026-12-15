import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { AuthProvider } from '../auth/AuthContext'
import RequireRole from '../auth/RequireRole'
import UnauthorizedPage from '../pages/UnauthorizedPage'

function renderGuarded(initialUser, allowedRoles, initialEntry = '/protected') {
  return render(
    <AuthProvider initialUser={initialUser}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route
            path="/protected"
            element={
              <RequireRole allowedRoles={allowedRoles}>
                <div>Protected Content</div>
              </RequireRole>
            }
          />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  )
}

describe('RequireRole', () => {
  it('redirects a candidate away from an admin-only route', () => {
    renderGuarded({ id: 2, email: 'cand@example.com', role: 'candidate' }, ['admin'])
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
    expect(screen.getByText(/^access restricted$/i)).toBeInTheDocument()
  })

  it('redirects a guest away from a candidate route', () => {
    renderGuarded(null, ['candidate'])
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
    expect(screen.getByText(/^access restricted$/i)).toBeInTheDocument()
  })

  it('renders protected content when role matches', () => {
    renderGuarded({ id: 1, email: 'admin123', role: 'admin' }, ['admin'])
    expect(screen.getByText('Protected Content')).toBeInTheDocument()
  })
})
