import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { api, ApiError, type User } from './api'

type Auth = { user: User | null; loading: boolean; error: string; token: string | null; login: (email: string, password: string) => Promise<void>; logout: () => void; signOutToHome: () => void; retry: () => void; updateUser: (user: User) => void }
const Context = createContext<Auth | null>(null)
const key = 'hotelhub_token'
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const logout = useCallback(() => { sessionStorage.removeItem(key); setUser(null); setError('') }, [])
  function signOutToHome() {
    flushSync(logout)
    window.location.replace('/')
  }
  useEffect(() => {
    if (!user) return
    const token = sessionStorage.getItem(key)
    try {
      const payload = JSON.parse(atob((token || '').split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))) as { exp?: number }
      if (typeof payload.exp !== 'number') { logout(); return }
      const delay = payload.exp * 1000 - Date.now()
      if (delay <= 0) { logout(); return }
      const timer = window.setTimeout(logout, Math.min(delay, 2147483647))
      return () => window.clearTimeout(timer)
    } catch { logout() }
  }, [user, logout])
  useEffect(() => {
    let active = true
    const token = sessionStorage.getItem(key)
    if (!token) { setLoading(false); return }
    setLoading(true)
    api<User>('/auth/me', {}, token).then(value => { if (active) { setUser(value); setError('') } }).catch(err => {
      if (!active) return
      if (err instanceof ApiError && err.status === 401) logout()
      else { setUser(null); setError('Unable to restore your session. Please try again.') }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [attempt, logout])
  async function login(email: string, password: string) {
    const result = await api<{ access_token: string }>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })
    const current = await api<User>('/auth/me', {}, result.access_token)
    sessionStorage.setItem(key, result.access_token); setUser(current); setError('')
  }
  return <Context.Provider value={{ user, loading, error, token: user ? sessionStorage.getItem(key) : null, login, logout, signOutToHome, retry: () => setAttempt(n => n + 1), updateUser: setUser }}>{children}</Context.Provider>
}
export function useAuth() { const value = useContext(Context); if (!value) throw new Error('AuthProvider missing'); return value }
