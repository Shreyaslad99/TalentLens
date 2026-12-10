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
  const bootStart = useRef(Date.now())

  const refreshAuth = useCallback(async () => {
    setLoading(true)
    try {
      const session = await authApi.getSession()
      setBackendReady(true)
      setUser(session?.authenticated && session.user ? session.user : null)
      setLoading(false)
    } catch (err) {
      if (isNetworkError(err) && Date.now() - bootStart.current < BACKEND_BOOT_TIMEOUT) {
        setBackendReady(false)
        retryTimer.current = setTimeout(() => refreshAuth(), RETRY_INTERVAL)
      } else {
        setBackendReady(true)
        setUser(null)
        setLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    if (initialUser === undefined) {
      bootStart.current = Date.now()
      refreshAuth()
    }
    return () => {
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
      <div style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        justifyContent: 'center', minHeight: '100vh', gap: '12px',
        fontFamily: 'sans-serif', color: '#64748b',
      }}>
        <div style={{
          width: 36, height: 36, border: '3px solid #e2e8f0',
          borderTop: '3px solid #38bdf8', borderRadius: '50%',
          animation: 'spin 0.8s linear infinite',
        }} />
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
        <span style={{ fontSize: 14 }}>Connecting to server…</span>
      </div>
    )
  }

  return (
    <AuthContext.Provider
      value={{ user, role, isAuthenticated: Boolean(user), loading, login, register, logout, refreshAuth }}
    >
      {children}
    </AuthContext.Provider>
  )
}
