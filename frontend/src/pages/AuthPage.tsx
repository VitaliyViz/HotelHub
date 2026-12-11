import { useState, type FormEvent } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Shell, buttonClass, inputClass } from '../components/Layout'

export function AuthPage({ signup }: { signup: boolean }) {
  const [name, setName] = useState(''), [email, setEmail] = useState(''), [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false), [error, setError] = useState('')
  const { login } = useAuth()
  const next = new URLSearchParams(location.search).get('next') || ''
  const destination = /^\/booking\/[0-9a-f-]{36}(\?|$)/i.test(next) || /^\/account(?:\/bookings(?:\/[0-9a-f-]{36})?|\/profile|\/loyalty|\/notifications)?(?:\?|$)/i.test(next) ? next : '/'
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('')
    let registered = false
    try {
      if (signup) await api('/auth/register', { method: 'POST', body: JSON.stringify({ name, email, password }) })
      registered = signup
      await login(email, password)
      location.href = destination
    } catch (err) { setError(registered ? 'Account created. Please sign in to continue.' : err instanceof Error ? err.message : 'Unable to sign in. Please try again.') }
    finally { setBusy(false) }
  }
  return <Shell><main className="mx-auto min-h-[65vh] max-w-lg px-6 py-16"><p className="text-xs uppercase tracking-[.22em] text-sage">Welcome to HotelHub</p><h1 className="mt-3 font-display text-5xl">{signup ? 'Create account' : 'Welcome back'}</h1><p className="mt-4 text-black/60">{signup ? 'Create an account for your future stays.' : 'Sign in to your account.'}</p><form onSubmit={submit} className="mt-8 space-y-5 rounded-xl bg-white p-7 shadow-sm">{signup && <label className="block text-sm">Name<input className={inputClass} required maxLength={200} autoComplete="name" value={name} onChange={e => setName(e.target.value)}/></label>}<label className="block text-sm">Email<input className={inputClass} type="email" required autoComplete="email" value={email} onChange={e => setEmail(e.target.value)}/></label><label className="block text-sm">Password<input className={inputClass} type="password" required maxLength={1024} autoComplete={signup ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)}/></label>{error && <p role="alert" className="text-sm text-red-700">{error}</p>}<button disabled={busy} className={`${buttonClass} w-full`}>{busy ? 'Please wait…' : signup ? 'Create account' : 'Sign in'}</button><p className="text-sm text-black/60">{signup ? 'Already have an account?' : 'New to HotelHub?'} <a className="font-semibold text-forest underline" href={`${signup ? '/signin' : '/signup'}${destination !== '/' ? `?next=${encodeURIComponent(destination)}` : ''}`}>{signup ? 'Sign in' : 'Create an account'}</a></p></form></main></Shell>
}
