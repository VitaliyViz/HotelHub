import { useCallback, useEffect, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'

export function Modal({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null; ref.current?.focus()
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
      if (e.key !== 'Tab' || !ref.current) return
      const items = Array.from(ref.current.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled), select:not(:disabled), a[href]'))
      if (!items.length) { e.preventDefault(); return }
      if (e.shiftKey && (document.activeElement === items[0] || document.activeElement === ref.current)) { e.preventDefault(); items[items.length - 1].focus() }
      else if (!e.shiftKey && document.activeElement === items[items.length - 1]) { e.preventDefault(); items[0].focus() }
    }
    document.addEventListener('keydown', key); return () => { document.removeEventListener('keydown', key); previous?.focus() }
  }, [close])
  return <div role="dialog" aria-modal="true" aria-labelledby="admin-dialog-title" className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-black/50 p-4"><div ref={ref} tabIndex={-1} className="my-6 max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl bg-white p-6 shadow-2xl sm:p-8"><div className="flex justify-between gap-5"><h2 id="admin-dialog-title" className="font-display text-3xl">{title}</h2><button onClick={close} aria-label="Close dialog" className="grid size-9 shrink-0 place-items-center rounded-full bg-ivory"><X size={18}/></button></div>{children}</div></div>
}
export function useAdminApi() {
  const { token, logout } = useAuth()
  return useCallback(async <T,>(path: string, options: RequestInit = {}) => {
    try { return await api<T>(`/admin${path}`, options, token || undefined) } catch (e) { if (e instanceof ApiError && e.status === 401) logout(); throw e }
  }, [token, logout])
}
