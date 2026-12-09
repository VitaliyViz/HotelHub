import { useEffect, useState } from 'react'
import { CircleCheck, CircleHelp, CircleX, Hotel } from 'lucide-react'

type ConnectionStatus = 'checking' | 'connected' | 'unavailable'

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '')

function App() {
  const [status, setStatus] = useState<ConnectionStatus>('checking')

  useEffect(() => {
    const controller = new AbortController()

    async function checkHealth() {
      try {
        const response = await fetch(`${apiBaseUrl}/health`, { signal: controller.signal })
        const data: unknown = await response.json()
        if (!response.ok || typeof data !== 'object' || data === null || !('status' in data) || data.status !== 'ok') {
          throw new Error('Unexpected health response')
        }
        setStatus('connected')
      } catch {
        if (!controller.signal.aborted) setStatus('unavailable')
      }
    }

    void checkHealth()
    return () => controller.abort()
  }, [])

  const statusText = {
    checking: 'Checking backend connection',
    connected: 'Backend connected',
    unavailable: 'Backend unavailable',
  }[status]
  const StatusIcon = { checking: CircleHelp, connected: CircleCheck, unavailable: CircleX }[status]

  return (
    <div className="min-h-screen bg-ivory text-charcoal">
      <header className="border-b border-forest/10 bg-white">
        <div className="mx-auto flex max-w-5xl items-center gap-3 px-6 py-6">
          <Hotel aria-hidden="true" className="h-6 w-6 text-forest" />
          <span className="font-display text-2xl font-semibold text-forest">HotelHub</span>
        </div>
      </header>
      <main className="mx-auto flex max-w-5xl flex-col items-start px-6 py-20 sm:py-28">
        <p className="mb-5 text-sm font-semibold tracking-[0.2em] text-forest uppercase">Welcome to HotelHub</p>
        <h1 className="max-w-2xl font-display text-5xl leading-tight text-forest sm:text-6xl">A thoughtful stay starts here.</h1>
        <p className="mt-6 max-w-xl text-lg leading-relaxed text-charcoal/80">HotelHub brings room discovery and hotel management together in one place.</p>
        <div role="status" aria-live="polite" className="mt-10 flex items-center gap-3 rounded-lg border border-forest/15 bg-white px-5 py-4 text-sm text-forest">
          <StatusIcon aria-hidden="true" className="h-5 w-5 shrink-0" />
          <span>{statusText}</span>
        </div>
      </main>
    </div>
  )
}

export default App
