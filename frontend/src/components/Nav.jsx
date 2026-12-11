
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

  const navLinkClass = ({ isActive }) =>
    `rounded-xl px-4 py-2.5 text-sm font-semibold transition-all duration-200 ${
      isActive
        ? 'bg-white text-primary shadow-sm ring-1 ring-blue-100'
        : 'text-slate-500 hover:bg-white/70 hover:text-slate-900'
    }`

  return (
    <header className="sticky top-0 z-40 border-b border-blue-100/70 bg-white/90 shadow-sm shadow-blue-950/[0.03] backdrop-blur-xl">
      <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-10">

        {/* Brand */}
        <Link
          to="/"
          className="group flex shrink-0 items-center gap-3 no-underline"
          onClick={() => setMobileOpen(false)}
        >
          <span
            className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-blue-800 text-sm font-extrabold tracking-tight text-white shadow-lg shadow-blue-600/20 transition-all duration-300 group-hover:scale-105 group-hover:shadow-blue-600/30"
            aria-hidden="true"
          >
            TL
          </span>

          <div className="flex flex-col leading-tight">
            <span className="font-heading text-lg font-extrabold tracking-tight text-slate-900">
              Talent<span className="text-blue-600">Lens</span>
            </span>
            <span className="mt-1 text-[9px] font-bold uppercase tracking-[0.16em] text-slate-400">
              Intelligent Hiring Platform
            </span>
          </div>
        </Link>

        {/* Desktop navigation */}
        <nav
          aria-label="Main navigation"
          className="hidden items-center gap-1 rounded-2xl border border-slate-100 bg-slate-50/80 p-1.5 md:flex"
        >
          {links.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={navLinkClass}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        {/* Desktop user section */}
        <div className="hidden items-center gap-3 md:flex">
          {user && (
            <>
              <div className="flex items-center gap-2.5 rounded-xl border border-slate-100 bg-white px-3 py-2 transition-colors hover:border-blue-100">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-50 to-indigo-100 text-sm font-bold uppercase text-blue-700">
                  {user.email?.charAt(0) || 'U'}
                </span>

                <div className="flex max-w-[170px] flex-col leading-tight">
                  <span className="truncate text-xs font-bold text-slate-800">
                    {user.email}
                  </span>
                  <span className="mt-1 text-[10px] font-medium capitalize text-slate-400">
                    {user.role}
                  </span>
                </div>
              </div>

              <Button variant="ghost" size="sm" onClick={handleLogout}>
                Sign Out
              </Button>
            </>
          )}
        </div>

        {/* Mobile menu toggle */}
        <button
          type="button"
          aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen((prev) => !prev)}
          className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 shadow-sm transition-all hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700 md:hidden"
        >
          <svg
            className="h-5 w-5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            aria-hidden="true"
          >
            {mobileOpen ? (
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            ) : (
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
            )}
          </svg>
        </button>
      </div>

      {/* Mobile navigation */}
      {mobileOpen && (
        <nav
          aria-label="Mobile navigation"
          className="border-t border-slate-100 bg-white px-4 py-4 shadow-lg shadow-slate-900/5 md:hidden"
        >
          <div className="mx-auto flex max-w-[1440px] flex-col gap-1">
            {links.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `rounded-xl px-4 py-3 text-sm font-semibold transition-colors ${
                    isActive
                      ? 'bg-blue-50 text-blue-700'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}

            {user && (
              <div className="mt-3 flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-slate-800">
                    {user.email}
                  </p>
                  <p className="mt-1 text-[10px] capitalize text-slate-400">
                    {user.role}
                  </p>
                </div>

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
