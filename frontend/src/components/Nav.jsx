import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import Button from './Button'

const NAV_LINKS_BY_ROLE = {
  guest: [
    { to: '/', label: 'Home' },
    { to: '/jobs', label: 'Open Jobs' },
    { to: '/login', label: 'Sign In' },
    { to: '/register', label: 'Register' },
  ],
  candidate: [
    { to: '/jobs', label: 'Open Jobs' },
    { to: '/applications', label: 'My Applications' },
    { to: '/self-check', label: 'Self-Check' },
  ],
  admin: [
    { to: '/admin', label: 'Jobs' },
    { to: '/admin/jobs/new', label: 'New Job' },
    { to: '/admin/settings', label: 'Settings' },
  ],
}

export default function Nav() {
  const { user, role, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  const links = NAV_LINKS_BY_ROLE[role] || NAV_LINKS_BY_ROLE.guest

  const handleLogout = async () => {
    await logout()
    setMobileOpen(false)
    navigate('/login')
  }

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-card">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3">
        <Link to="/" className="flex items-center gap-2.5 text-foreground no-underline">
          <span
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-xs font-bold text-on-primary"
            aria-hidden="true"
          >
            TL
          </span>
          <div className="leading-tight">
            <span className="font-heading text-base font-bold tracking-tight text-foreground">
              TalentLens
            </span>
            <span className="hidden text-xs text-muted-foreground sm:block">
              Privacy-first screening
            </span>
          </div>
        </Link>

        {/* Desktop navigation */}
        <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">
          {links.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `rounded-md px-3 py-1.5 text-sm font-medium transition-colors duration-150 ${
                  isActive
                    ? 'bg-primary text-on-primary'
                    : 'text-foreground hover:bg-muted'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="hidden items-center gap-3 md:flex">
          {user && (
            <>
              <span className="text-xs text-muted-foreground">
                {user.email} ({user.role})
              </span>
              <Button variant="ghost" size="sm" onClick={handleLogout}>
                Sign Out
              </Button>
            </>
          )}
        </div>

        {/* Mobile toggle */}
        <button
          type="button"
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen((prev) => !prev)}
          className="inline-flex items-center justify-center rounded-md border border-border p-2 text-foreground hover:bg-muted md:hidden cursor-pointer"
        >
          <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
            {mobileOpen ? (
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            ) : (
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
            )}
          </svg>
        </button>
      </div>

      {/* Mobile menu */}
      {mobileOpen && (
        <nav
          aria-label="Mobile navigation"
          className="border-t border-border bg-card px-4 py-3 md:hidden"
        >
          <div className="flex flex-col gap-1">
            {links.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `rounded-md px-3 py-2 text-sm font-medium ${
                    isActive
                      ? 'bg-primary text-on-primary'
                      : 'text-foreground hover:bg-muted'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
            {user && (
              <div className="mt-2 flex items-center justify-between border-t border-border pt-2">
                <span className="text-xs text-muted-foreground">
                  {user.email} ({user.role})
                </span>
                <Button variant="ghost" size="sm" onClick={handleLogout}>
                  Sign Out
                </Button>
              </div>
            )}
          </div>
        </nav>
      )}
    </header>
  )
}
