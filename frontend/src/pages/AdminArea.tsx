import { useCallback, useEffect, useRef, useState } from 'react'
import { BedDouble, CalendarDays, ConciergeBell, CreditCard, DoorOpen, House, LayoutDashboard, Leaf, LogOut, Menu, RefreshCw, X } from 'lucide-react'
import { ApiError, type Booking, type Page, type Room } from '../api'
import { useAuth } from '../auth'
import { Shell } from '../components/Layout'
import { CatalogManagement } from './AdminCatalog'
import { Modal, useAdminApi } from './AdminShared'
import { Dashboard, Reports } from './AdminReports'
import { handleAreaLink, navigate } from '../navigation'

const nav = [['Dashboard', LayoutDashboard], ['Bookings', CalendarDays], ['Rooms', BedDouble], ['Categories', DoorOpen], ['Services', ConciergeBell], ['Reports', CreditCard]] as const
const statuses = ['Pending', 'Confirmed', 'CheckedIn', 'Completed', 'Cancelled'] as const
const primary = 'inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-forest px-4 text-sm font-semibold text-white hover:bg-[#172e26] disabled:opacity-50'
const secondary = 'inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-black/10 bg-white px-4 text-sm font-semibold text-forest hover:bg-ivory disabled:opacity-50'
const field = 'mt-2 h-11 w-full rounded-lg border border-black/10 bg-white px-3 text-sm focus:border-sage'
function Status({ value }: { value: Booking['status'] }) {
  const colors = { Pending: 'bg-amber-100 text-amber-900', Confirmed: 'bg-emerald-100 text-emerald-900', CheckedIn: 'bg-blue-100 text-blue-900', Completed: 'bg-slate-200 text-slate-800', Cancelled: 'bg-red-100 text-red-900' }
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-semibold ${colors[value]}`}><span className="size-1.5 rounded-full bg-current"/>{value === 'CheckedIn' ? 'Checked in' : value}</span>
}
function message(e: unknown) {
  if (!(e instanceof ApiError)) return 'Unable to connect to the server. Please try again.'
  if (e.status === 403) return 'Access denied. Administrator permission is required.'
  if (e.status === 404) return 'The requested resource was not found.'
  if (e.status === 409) return `Booking conflict: ${e.message}`
  if (e.status === 422) return `Invalid values: ${e.message}`
  return e.message
}
const money = (value: string, currency: string) => `${value} ${currency}`
const timestamp = (value: string | null) => value ? new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Kyiv' }).format(new Date(value)) + ' (Kyiv)' : '—'
function action(b: Booking) {
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
  if (b.status === 'Pending') return { label: 'Confirm', endpoint: 'confirm' }
  if (b.status === 'Confirmed' && today >= b.check_in && today < b.check_out) return { label: 'Check in', endpoint: 'check-in' }
  if (b.status === 'CheckedIn') return { label: 'Check out', endpoint: 'check-out' }
  return null
}
function Bookings({ search }: { search: string }) {
  const request = useAdminApi()
  const [filters, setFilters] = useState({ status: '', room_id: '', customer_id: '' }), [applied, setApplied] = useState(filters)
  const [page, setPage] = useState(1), [revision, refresh] = useState(0)
  const [data, setData] = useState<Page<Booking> | null>(null), [rooms, setRooms] = useState<Record<string, Room>>({})
  const [loading, setLoading] = useState(true), [error, setError] = useState('')
  const [selected, setSelected] = useState<Booking | null>(null), [detailLoading, setDetailLoading] = useState(false), [detailError, setDetailError] = useState('')
  const [transition, setTransition] = useState<Booking | null>(null), [mutationError, setMutationError] = useState(''), [pending, setPending] = useState(false), [uncertain, setUncertain] = useState(false)
  const submitting = useRef(false), sequence = useRef(0)
  useEffect(() => {
    let active = true; setLoading(true); setError('')
    const params = new URLSearchParams({ page: String(page), page_size: '20' }); Object.entries(applied).forEach(([k, v]) => { if (v.trim()) params.set(k, v.trim()) })
    request<Page<Booking>>(`/bookings?${params}`).then(async result => {
      if (!active) return; setData(result)
      const values = await Promise.all([...new Set(result.items.map(b => b.room_id))].map(async id => { try { return [id, await request<Room>(`/rooms/${encodeURIComponent(id)}`)] as const } catch { return null } }))
      if (active) setRooms(Object.fromEntries(values.filter(v => v !== null)))
    }).catch(e => { if (active) { setData(null); setError(message(e)) } }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [request, applied, page, revision])
  useEffect(() => {
    const id = new URLSearchParams(search).get('booking')
    sequence.current++
    if (!id) { setSelected(null); setDetailLoading(false); setDetailError(''); return }
    let active = true; setDetailLoading(true); setDetailError('')
    request<Booking>('/bookings/' + encodeURIComponent(id)).then(b => { if (active) setSelected(b) }).catch(e => { if (active) { setDetailError(message(e)); setSelected({ id } as Booking) } }).finally(() => { if (active) setDetailLoading(false) })
    return () => { active = false }
  }, [request, search])
  async function details(b: Booking) {
    const current = ++sequence.current; setSelected(b); setDetailLoading(true); setDetailError('')
    try {
      const result = await request<Booking>(`/bookings/${encodeURIComponent(b.id)}`); if (current !== sequence.current) return; setSelected(result)
      try { const room = await request<Room>(`/rooms/${encodeURIComponent(result.room_id)}`); if (current === sequence.current) setRooms(old => ({ ...old, [room.id]: room })) } catch { /* The room UUID remains visible. */ }
    } catch (e) { if (current === sequence.current) setDetailError(message(e)) } finally { if (current === sequence.current) setDetailLoading(false) }
  }
  async function submit() {
    if (!transition || submitting.current || uncertain) return
    const next = action(transition); if (!next) { setMutationError('This action is no longer available. Refresh the booking.'); return }
    submitting.current = true; setPending(true); setMutationError('')
    try { await request<Booking>(`/bookings/${encodeURIComponent(transition.id)}/${next.endpoint}`, { method: 'POST' }); setTransition(null); refresh(n => n + 1); if (selected?.id === transition.id) await details(selected) }
    catch (e) { if (!(e instanceof ApiError) || e.status >= 500) { setUncertain(true); setMutationError('The result could not be verified. Close this dialog to reload the booking before trying again.') } else setMutationError(message(e)) } finally { submitting.current = false; setPending(false) }
  }
  const closeDetails = useCallback(() => {
    sequence.current++; setSelected(null)
    const params = new URLSearchParams(location.search)
    if (params.has('booking')) {
      params.delete('booking')
      const query = params.toString()
      navigate(location.pathname + (query ? `?${query}` : '') + location.hash, true)
    }
  }, [])
  const closeTransition = useCallback(() => { if (!submitting.current) { if (uncertain) { location.reload(); return } setTransition(null); setMutationError('') } }, [uncertain])
  const roomName = (id: string) => rooms[id] ? `Room ${rooms[id].number} · ${rooms[id].category.name}` : id
  return <>
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4"><div><h1 className="font-display text-3xl">Booking management</h1><p className="mt-1 text-sm text-black/50">View and manage hotel bookings.</p></div><button className={secondary} disabled={loading} onClick={() => refresh(n => n + 1)}><RefreshCw size={16}/> Refresh</button></div>
    <form className="mb-6 grid gap-4 rounded-xl bg-white p-5 md:grid-cols-4" onSubmit={e => { e.preventDefault(); setPage(1); setApplied(filters) }}><label className="text-xs font-semibold text-black/60">Status<select className={field} value={filters.status} onChange={e => setFilters({ ...filters, status: e.target.value })}><option value="">All statuses</option>{statuses.map(s => <option key={s} value={s}>{s === 'CheckedIn' ? 'Checked in' : s}</option>)}</select></label>{(['room_id', 'customer_id'] as const).map(key => <label key={key} className="text-xs font-semibold text-black/60">{key === 'room_id' ? 'Room UUID' : 'Customer UUID'}<input className={field} value={filters[key]} onChange={e => setFilters({ ...filters, [key]: e.target.value })}/></label>)}<div className="flex items-end gap-2"><button className={primary}>Apply filters</button><button type="button" className={secondary} onClick={() => { const empty = { status: '', room_id: '', customer_id: '' }; setFilters(empty); setApplied(empty); setPage(1) }}>Clear</button></div></form>
    {error && <p role="alert" className="mb-5 rounded-lg bg-red-50 p-4 text-sm text-red-800">{error}</p>}
    <section className="overflow-hidden rounded-xl bg-white">{loading ? <p role="status" className="p-6">Loading bookings…</p> : data && !data.items.length ? <p className="p-6">No bookings found.</p> : data && <><div className="overflow-x-auto"><table className="w-full min-w-[1000px] text-left text-sm"><thead className="bg-ivory text-[10px] uppercase tracking-wider text-black/55"><tr>{['Booking UUID', 'Customer UUID', 'Room', 'Stay', 'Total', 'Status', 'Actions'].map(h => <th key={h} className="px-5 py-3 font-semibold">{h}</th>)}</tr></thead><tbody className="divide-y divide-black/5">{data.items.map(b => <tr key={b.id} className="hover:bg-ivory/60"><td className="px-5 py-4 text-xs">{b.id}</td><td className="px-5 py-4 text-xs">{b.customer_id}</td><td className="px-5 py-4">{roomName(b.room_id)}</td><td className="whitespace-nowrap px-5 py-4">{b.check_in} – {b.check_out}</td><td className="whitespace-nowrap px-5 py-4">{money(b.total, b.currency)}</td><td className="px-5 py-4"><Status value={b.status}/></td><td className="px-5 py-4"><div className="flex gap-2">{action(b) && <button className="rounded-md bg-forest px-3 py-1.5 text-xs font-semibold text-white" onClick={() => { setMutationError(''); setTransition(b) }}>{action(b)?.label}</button>}<button className="rounded-md border border-black/10 px-3 py-1.5 text-xs font-semibold" onClick={() => details(b)}>Details</button></div></td></tr>)}</tbody></table></div><div className="flex flex-wrap items-center justify-between gap-3 border-t border-black/5 p-5 text-sm"><span>Page {data.page} · {data.total} bookings</span><div className="flex gap-2"><button className={secondary} disabled={page <= 1} onClick={() => setPage(n => n - 1)}>Previous</button><button className={secondary} disabled={page * data.page_size >= data.total} onClick={() => setPage(n => n + 1)}>Next</button></div></div></>}</section>
    {selected && !transition && <Modal title="Booking details" close={closeDetails}>{detailLoading ? <p role="status" className="mt-6">Loading booking details…</p> : detailError ? <p role="alert" className="mt-6 text-red-800">{detailError}</p> : <div className="mt-6 space-y-5 text-sm"><Status value={selected.status}/><dl className="grid gap-3 sm:grid-cols-2">{[['Booking UUID', selected.id], ['Customer UUID', selected.customer_id], ['Room', roomName(selected.room_id)], ['Room UUID', selected.room_id], ['Category UUID', selected.category_id], ['Check in', selected.check_in], ['Check out', selected.check_out], ['Pricing strategy', selected.pricing_strategy], ['Room subtotal', money(selected.room_subtotal, selected.currency)], ['Total', money(selected.total, selected.currency)], ['Created', timestamp(selected.created_at)], ['Updated', timestamp(selected.updated_at)], ['Confirmed', timestamp(selected.confirmed_at)], ['Checked in', timestamp(selected.checked_in_at)], ['Completed', timestamp(selected.completed_at)], ['Cancelled', timestamp(selected.cancelled_at)]].map(([label, value]) => <div key={label} className="min-w-0"><dt className="text-xs font-semibold text-black/50">{label}</dt><dd className="mt-1 break-all">{value}</dd></div>)}</dl><div><h3 className="font-semibold">Nightly rates</h3><ul className="mt-2 space-y-1">{selected.nightly_rates.map(rate => <li key={rate.date}>{rate.date}: {money(rate.rate, selected.currency)}</li>)}</ul></div><div><h3 className="font-semibold">Additional services</h3>{selected.services.length ? <ul className="mt-2 space-y-2">{selected.services.map(s => <li key={s.service_id} className="break-all">{s.type} · {s.description} · {s.quantity} × {money(s.unit_price, selected.currency)} = {money(s.line_total, selected.currency)}<br/><span className="text-xs text-black/50">Service UUID: {s.service_id}</span></li>)}</ul> : <p className="mt-2 text-black/50">No additional services.</p>}</div>{action(selected) && <button className={primary} onClick={() => { setMutationError(''); setTransition(selected) }}>{action(selected)?.label}</button>}</div>}</Modal>}
    {transition && <Modal title={`${action(transition)?.label || 'Update'} booking`} close={closeTransition}><p className="mt-5 text-sm text-black/60">Are you sure you want to {action(transition)?.label.toLowerCase()} booking <span className="break-all font-semibold">{transition.id}</span>?</p>{mutationError && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">{mutationError}</p>}<div className="mt-6 flex justify-end gap-3"><button className={secondary} onClick={closeTransition} disabled={pending}>Cancel</button><button className={primary} onClick={submit} disabled={pending || uncertain}>{pending ? 'Saving…' : action(transition)?.label}</button></div></Modal>}
  </>
}
export function AdminArea({ path, search }: { path: string; search: string }) {
  const { user, loading, error, retry, signOutToHome } = useAuth(); const [open, setOpen] = useState(false)
  const slug = path.slice('/admin'.length).replace(/^\//, ''), section = nav.find(([name]) => name.toLowerCase() === (slug || 'dashboard'))?.[0]
  useEffect(() => { setOpen(false) }, [path, search])
  if (loading || error || !user || user.role !== 'Administrator') return <Shell><main className="mx-auto min-h-[60vh] max-w-7xl px-6 py-16">{loading ? <p role="status">Loading…</p> : error ? <p role="alert">{error} <button className="underline" onClick={retry}>Retry</button></p> : !user ? <p>Please <a className="underline" href="/signin">sign in</a> to continue.</p> : <p>Access denied. Administrator permission is required.</p>}</main></Shell>
  return <div onClick={event => { if (handleAreaLink(event, '/admin')) setOpen(false) }} className="min-h-screen bg-ivory lg:flex">{open && <button className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={() => setOpen(false)} aria-label="Close navigation overlay"/>}<aside className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-forest p-6 text-white shadow-2xl transition-transform lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:translate-x-0 lg:shadow-none ${open ? 'translate-x-0' : '-translate-x-full'}`}><div className="flex items-center justify-between"><a href="/admin" className="flex items-center gap-3" aria-label="HotelHub admin dashboard"><span className="grid size-9 place-items-center rounded-full border border-white/40"><Leaf size={17}/></span><span><span className="block font-display text-xl">HotelHub</span><span className="block text-[9px] uppercase tracking-[.2em] text-white/55">Administration</span></span></a><button onClick={() => setOpen(false)} className="grid size-9 place-items-center rounded-full bg-white/10 lg:hidden" aria-label="Close navigation"><X size={18}/></button></div><nav className="mt-10 flex-1 space-y-1" aria-label="Admin navigation">{nav.map(([name, Icon]) => <a key={name} href={name === 'Dashboard' ? '/admin' : `/admin/${name.toLowerCase()}`} aria-current={section === name ? 'page' : undefined} className={`flex w-full items-center gap-3 rounded-lg px-4 py-3 text-sm ${section === name ? 'bg-white/15 text-white' : 'text-white/65 hover:bg-white/5 hover:text-white'}`}><Icon size={18}/>{name}</a>)}</nav><a href="/" onClick={event => handleAreaLink(event, '/')} className="flex items-center gap-3 border-t border-white/10 pt-5 text-sm text-white/70 hover:text-white"><House size={17}/> Customer website</a><button onClick={signOutToHome} className="mt-5 flex items-center gap-3 text-sm text-white/70 hover:text-white"><LogOut size={17}/> Log out</button></aside><main className="min-w-0 flex-1"><header className="sticky top-0 z-20 flex h-20 items-center justify-between border-b border-black/5 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-10"><div className="flex min-w-0 items-center gap-3"><button className="grid size-10 shrink-0 place-items-center rounded-lg bg-ivory lg:hidden" onClick={() => setOpen(true)} aria-label="Open admin navigation"><Menu/></button><div><p className="font-display text-2xl">{section || 'Page not found'}</p><p className="hidden text-xs text-black/50 sm:block">{new Intl.DateTimeFormat('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Europe/Kyiv' }).format(new Date())}</p></div></div><div className="flex items-center gap-3"><div className="hidden text-right sm:block"><p className="text-sm font-semibold">{user.name}</p><p className="text-xs text-black/50">Administrator</p></div><span className="grid size-10 place-items-center rounded-full bg-gold font-display font-semibold text-forest">{user.name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</span></div></header><div className="p-4 sm:p-6 lg:p-10">{section === 'Dashboard' ? <Dashboard/> : section === 'Reports' ? <Reports/> : section === 'Bookings' ? <Bookings search={search}/> : section === 'Rooms' || section === 'Categories' || section === 'Services' ? <CatalogManagement key={section} section={section}/> : <section className="rounded-xl bg-white p-6"><h1 className="font-display text-3xl">{section || 'Page not found'}</h1><p className="mt-3 text-sm text-black/60">This administration page does not exist.</p></section>}</div></main></div>
}
