
import { useCallback, useEffect, useRef, useState } from 'react'
import { authApi } from '../api/client'
import { AuthContext } from './useAuth'

// How long to keep retrying when the backend is starting up (ms)
const BACKEND_BOOT_TIMEOUT = 60_000
const RETRY_INTERVAL = 2_000

function isNetworkError(err) {
  return (
    err instanceof TypeError ||
    err?.status === 503 ||
    err?.message?.includes('Failed to fetch') ||
    err?.message?.includes('NetworkError')
  )
}

export function AuthProvider({ children, initialUser = undefined }) {
  const [user, setUser] = useState(initialUser ?? null)
  const [loading, setLoading] = useState(initialUser === undefined)
  const [backendReady, setBackendReady] = useState(true)
  const retryTimer = useRef(null)
  const bootStart = useRef(null)

  const refreshAuth = useCallback(async function refreshSession() {
    if (bootStart.current === null) {
      bootStart.current = Date.now()
    }
    setLoading(true)

    try {
      const session = await authApi.getSession()
      setBackendReady(true)
      setUser(session?.authenticated && session.user ? session.user : null)
      setLoading(false)
    } catch (err) {
      if (
        isNetworkError(err) &&
        Date.now() - bootStart.current < BACKEND_BOOT_TIMEOUT
      ) {
        setBackendReady(false)
        retryTimer.current = setTimeout(refreshSession, RETRY_INTERVAL)
      } else {
        setBackendReady(true)
        setUser(null)
        setLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    let active = true
    if (initialUser === undefined) {
      bootStart.current = Date.now()
      queueMicrotask(() => {
        if (active) refreshAuth()
      })
    }

    return () => {
      active = false
      if (retryTimer.current) clearTimeout(retryTimer.current)
    }
  }, [initialUser, refreshAuth])

  const login = useCallback(async (credentials) => {
    const data = await authApi.login(credentials)
    setUser({ id: data.id, email: data.email, role: data.role })
    return data
  }, [])

  const register = useCallback(async (payload) => {
    const data = await authApi.register(payload)
    setUser({ id: data.id, email: data.email, role: data.role })
    return data
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      setUser(null)
    }
  }, [])

  const role = user?.role || 'guest'

  if (!backendReady) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-background px-6 text-center">
        <div className="flex w-full max-w-sm flex-col items-center rounded-3xl border border-border bg-card px-8 py-10 shadow-xl shadow-slate-900/5">
          <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-blue-50">
            <div className="h-9 w-9 animate-spin rounded-full border-[3px] border-blue-100 border-t-primary" />
          </div>

          <h2 className="font-heading text-lg font-bold tracking-tight text-foreground">
            Connecting to TalentLens
          </h2>

          <p className="mt-2 max-w-xs text-sm leading-6 text-muted-foreground">
            We're establishing a connection with the server. Please wait a moment.
          </p>

          <div className="mt-6 flex items-center gap-2">
            <span className="h-2 w-2 animate-pulse rounded-full bg-accent" />
            <span className="text-xs font-semibold tracking-wide text-muted-foreground">
              Connecting to server…
            </span>
          </div>
        </div>
      </div>
    )
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        role,
        isAuthenticated: Boolean(user),
        loading,
        login,
        register,
        logout,
        refreshAuth,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
