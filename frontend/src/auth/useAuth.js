import { createContext, useContext } from 'react'

// Shared context — created here so both AuthProvider and useAuth reference the same object
export const AuthContext = createContext(null)

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
