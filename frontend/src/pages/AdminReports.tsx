import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { BedDouble, CalendarDays, CreditCard, Users, RefreshCw } from 'lucide-react'
import { ApiError, type Booking, type Page, type OccupancyReport, type RevenueReport, type CategoryPopularityReport, type ReturningCustomersReport } from '../api'
import { useAdminApi } from './AdminShared'

type Period = { start: string; end: string }
const primary = 'inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-forest px-4 text-sm font-semibold text-white hover:bg-[#172e26]'
const input = 'mt-2 h-11 w-full rounded-lg border border-black/10 bg-white px-3 text-sm focus:border-sage'
const card = 'rounded-xl bg-white p-6'
function kyivToday() { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()) }
function currentMonth(): Period {
  const [year, month] = kyivToday().split('-').map(Number)
  return { start: `${year}-${String(month).padStart(2, '0')}-01`, end: `${month === 12 ? year + 1 : year}-${String(month === 12 ? 1 : month + 1).padStart(2, '0')}-01` }
}
function currency(amount: string) { const [whole, decimal = '00'] = amount.split('.'); return `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}.${decimal.padEnd(2, '0')} UAH` }
function errorText(error: unknown) { return error instanceof ApiError ? error.status === 403 ? 'Access denied. Administrator permission is required.' : error.status === 401 ? 'Your session has expired.' : error.message : 'Unable to connect to the server.' }
type Load<T> = { data: T | null; loading: boolean; error: string; retry: () => void }
function useResource<T>(load: () => Promise<T>): Load<T> {
  const [data, setData] = useState<T | null>(null), [loading, setLoading] = useState(true), [error, setError] = useState(''), [revision, setRevision] = useState(0)
  useEffect(() => {
    let active = true; setLoading(true); setError(''); setData(null)
    load().then(value => { if (active) setData(value) }).catch(e => { if (active) setError(errorText(e)) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [load, revision])
  return { data, loading, error, retry: () => setRevision(n => n + 1) }
}
function useReport<T>(endpoint: string, period: Period, revision = 0) {
  const request = useAdminApi()
  const load = useCallback(() => request<T>(`/reports/${endpoint}?${new URLSearchParams(period)}`), [request, endpoint, period.start, period.end, revision])
  return useResource(load)
}
function State<T>({ resource, children }: { resource: Load<T>; children: (data: T) => ReactNode }) {
  if (resource.loading) return <p role="status" className="text-sm">Loading…</p>
  if (resource.error) return <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-800">{resource.error} <button className="underline" onClick={resource.retry}>Retry</button></p>
  return resource.data !== null ? children(resource.data) : null
}
function Bars({ items, unit }: { items: { label: string; value: number; display: string; key: string }[]; unit: string }) {
  const max = Math.max(0, ...items.map(item => item.value))
  if (!items.length) return <p className="mt-5 text-sm text-black/60">No data for this period.</p>
  return <div aria-label={`${unit} chart`} className="mt-6 space-y-4">{items.map(item => <div key={item.key}><div className="flex flex-wrap justify-between gap-2 text-sm"><span className="break-all">{item.label}</span><span>{item.display}</span></div><div className="mt-1 h-3 overflow-hidden rounded bg-ivory"><div className="h-full rounded bg-sage" style={{ width: `${max > 0 ? item.value / max * 100 : 0}%` }}/></div></div>)}</div>
}
function ReportTable({ headers, rows }: { headers: string[]; rows: { key: string; values: (string | number)[] }[] }) {
  if (!rows.length) return <p className="p-6 text-sm text-black/60">No data for this period.</p>
  return <div className="overflow-x-auto"><table className="w-full min-w-[420px] text-left text-sm"><thead className="bg-ivory text-[10px] uppercase tracking-wider text-black/55"><tr>{headers.map(h => <th key={h} className="px-5 py-3">{h}</th>)}</tr></thead><tbody className="divide-y divide-black/5">{rows.map(row => <tr key={row.key}>{row.values.map((v, i) => <td key={i} className="break-all px-5 py-4">{v}</td>)}</tr>)}</tbody></table></div>
}
export function Reports() {
  const [period, setPeriod] = useState(currentMonth), [draft, setDraft] = useState(period), [revision, setRevision] = useState(0), [error, setError] = useState('')
  const [view, setView] = useState<'occupancy' | 'revenue' | 'categories' | 'returning'>('occupancy')
  const occupancy = useReport<OccupancyReport>('occupancy', period, revision), revenue = useReport<RevenueReport>('monthly-revenue', period, revision), categories = useReport<CategoryPopularityReport>('category-popularity', period, revision), returning = useReport<ReturningCustomersReport>('returning-customers', period, revision)
  const tabs = [['occupancy', 'Occupancy'], ['revenue', 'Monthly revenue'], ['categories', 'Category popularity'], ['returning', 'Returning customers']] as const
  return <><div className="flex flex-col gap-5 xl:flex-row xl:items-end xl:justify-between"><div><h1 className="font-display text-3xl">Performance reports</h1><p className="mt-1 text-sm text-black/50">Explore hotel performance across a selected period.</p></div><form className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-4" onSubmit={e => { e.preventDefault(); if (!draft.start || !draft.end || draft.end <= draft.start) { setError('End date must be later than start date.'); return } setError(''); setPeriod({ ...draft }); setRevision(n => n + 1) }}><label className="text-xs font-semibold text-black/60">Start date<input required type="date" className={input} value={draft.start} onChange={e => setDraft({ ...draft, start: e.target.value })}/></label><label className="text-xs font-semibold text-black/60">End date (exclusive)<input required type="date" className={input} value={draft.end} onChange={e => setDraft({ ...draft, end: e.target.value })}/></label><button className={primary}><RefreshCw size={15}/> Apply</button></form></div><p className="mt-3 text-xs text-black/60">The end date is excluded. Showing {period.start} through the day before {period.end} (Europe/Kyiv).</p>{error && <p role="alert" className="mt-2 text-sm text-red-800">{error}</p>}
    <div className="mt-6 flex gap-2 overflow-x-auto pb-2" aria-label="Reports">{tabs.map(([key, name]) => <button key={key} onClick={() => setView(key)} aria-pressed={view === key} className={`shrink-0 rounded-full px-5 py-2.5 text-sm font-semibold ${view === key ? 'bg-forest text-white' : 'bg-white text-black/60'}`}>{name}</button>)}</div>
    <div className="mt-4">{view === 'occupancy' && <section className={card}><h2 className="font-display text-2xl">Occupancy</h2><div className="mt-6"><State resource={occupancy}>{d => <div className="grid gap-5 sm:grid-cols-3">{[['Occupancy', d.occupancy_percent === null ? 'N/A' : `${d.occupancy_percent}%`], ['Occupied room nights', d.occupied_room_nights], ['Available room nights', d.available_room_nights]].map(([label, value]) => <div key={label} className="rounded-lg bg-ivory p-4"><p className="text-sm text-black/60">{label}</p><p className="mt-2 font-display text-3xl">{value}</p></div>)}</div>}</State><p className="mt-4 text-xs text-black/50">Occupancy covers elapsed room nights only.</p></div></section>}
    {view === 'revenue' && <State resource={revenue}>{d => <div className="grid gap-6 xl:grid-cols-2"><section className={card}><h2 className="font-display text-2xl">Monthly revenue</h2><Bars unit="Monthly revenue" items={d.months.map(m => ({ key: m.month, label: m.month, value: Number(m.revenue), display: currency(m.revenue) }))}/></section><section className="overflow-hidden rounded-xl bg-white"><h2 className="p-6 font-display text-2xl">Report data</h2><ReportTable headers={['Month', 'Revenue']} rows={d.months.map(m => ({ key: m.month, values: [m.month, currency(m.revenue)] }))}/></section></div>}</State>}
    {view === 'categories' && <State resource={categories}>{d => <div className="grid gap-6 xl:grid-cols-2"><section className={card}><h2 className="font-display text-2xl">Category popularity</h2><Bars unit="Completed bookings by category" items={d.items.map(c => ({ key: c.category_id, label: c.category_name, value: c.completed_bookings, display: String(c.completed_bookings) }))}/></section><section className="overflow-hidden rounded-xl bg-white"><h2 className="p-6 font-display text-2xl">Report data</h2><ReportTable headers={['Category', 'Category UUID', 'Completed bookings']} rows={d.items.map(c => ({ key: c.category_id, values: [c.category_name, c.category_id, c.completed_bookings] }))}/></section></div>}</State>}
    {view === 'returning' && <State resource={returning}>{d => <section className="overflow-hidden rounded-xl bg-white"><div className="p-6"><h2 className="font-display text-2xl">Returning customers</h2><p className="mt-3 font-display text-3xl">{d.count}</p><p className="text-sm text-black/50">Customers in selected period</p></div><ReportTable headers={['Customer', 'Customer UUID', 'Completed bookings']} rows={d.customers.map(c => ({ key: c.customer_id, values: [c.name, c.customer_id, c.completed_bookings] }))}/></section>}</State>}</div>
  </>
}
function bookingLink(b: Booking) { return `/admin/bookings?booking=${encodeURIComponent(b.id)}` }
function BookingRows({ bookings }: { bookings: Booking[] }) {
  if (!bookings.length) return <p className="p-5 text-sm text-black/60">No bookings found.</p>
  return <div className="overflow-x-auto"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-ivory text-[10px] uppercase tracking-wider text-black/55"><tr>{['Booking UUID', 'Room UUID', 'Stay', 'Status', ''].map((h, i) => <th key={i} className="px-5 py-3">{h}</th>)}</tr></thead><tbody className="divide-y divide-black/5">{bookings.map(b => <tr key={b.id}><td className="px-5 py-4 text-xs">{b.id}</td><td className="px-5 py-4 text-xs">{b.room_id}</td><td className="whitespace-nowrap px-5 py-4">{b.check_in} – {b.check_out}</td><td className="px-5 py-4">{b.status === 'CheckedIn' ? 'Checked in' : b.status}</td><td className="px-5 py-4"><a className="font-semibold text-forest underline" href={bookingLink(b)}>Details</a></td></tr>)}</tbody></table></div>
}
export function Dashboard() {
  const [period] = useState(currentMonth), [today] = useState(kyivToday), request = useAdminApi()
  const occupancy = useReport<OccupancyReport>('occupancy', period), revenue = useReport<RevenueReport>('monthly-revenue', period), returning = useReport<ReturningCustomersReport>('returning-customers', period)
  const pendingLoad = useCallback(() => request<Page<Booking>>('/bookings?status=Pending&page=1&page_size=1'), [request])
  const bookingsLoad = useCallback(async () => {
    const first = await request<Page<Booking>>('/bookings?page=1&page_size=100')
    const pages = await Promise.all(Array.from({ length: Math.max(0, Math.ceil(first.total / 100) - 1) }, (_, i) => request<Page<Booking>>(`/bookings?page=${i + 2}&page_size=100`)))
    return [...first.items, ...pages.flatMap(p => p.items)]
  }, [request])
  const pending = useResource(pendingLoad), bookings = useResource(bookingsLoad)
  const metric = (name: string, icon: ReactNode, content: ReactNode) => <div className="rounded-xl bg-white p-5"><span className="grid size-10 place-items-center rounded-lg bg-ivory text-sage">{icon}</span><p className="mt-6 text-sm text-black/55">{name}</p><div className="mt-1 font-display text-3xl">{content}</div></div>
  return <><p className="mb-5 text-sm text-black/55">Current month: {period.start} to {period.end} (exclusive), Europe/Kyiv.</p><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
    {metric('Occupancy', <BedDouble size={19}/>, <State resource={occupancy}>{d => d.occupancy_percent === null ? 'N/A' : `${d.occupancy_percent}%`}</State>)}
    {metric('Completed booking revenue', <CreditCard size={19}/>, <State resource={revenue}>{d => currency(d.months.find(m => m.month === period.start.slice(0, 7))?.revenue ?? '0.00')}</State>)}
    {metric('Pending bookings', <CalendarDays size={19}/>, <State resource={pending}>{d => d.total}</State>)}
    {metric('Returning customers', <Users size={19}/>, <State resource={returning}>{d => d.count}</State>)}
    </div><div className="mt-6 grid gap-6 xl:grid-cols-[1.35fr_1fr]"><section className={card}><h2 className="font-display text-2xl">Occupancy overview</h2><p className="mt-2 text-sm text-black/55">Current month · elapsed room nights</p><div className="mt-6"><State resource={occupancy}>{d => <p className="text-sm">{d.occupied_room_nights} occupied / {d.available_room_nights} available room nights</p>}</State></div><a href="/admin/reports" className="mt-6 inline-block text-sm font-semibold text-forest underline">Full reports</a></section><section className="rounded-xl bg-forest p-6 text-white"><p className="text-xs uppercase tracking-widest text-gold">Front desk · {today}</p><h2 className="mt-2 font-display text-2xl">Scheduled arrivals & departures</h2><div className="mt-5"><State resource={bookings}>{data => { const arrivals = data.filter(b => b.check_in === today && (b.status === 'Pending' || b.status === 'Confirmed')); const departures = data.filter(b => b.check_out === today && b.status === 'CheckedIn'); return <><div className="grid grid-cols-2 gap-3">{[['Arrivals', arrivals.length], ['Departures', departures.length]].map(([name, count]) => <div key={name} className="rounded-lg bg-white/10 p-4"><p className="text-3xl font-semibold">{count}</p><p className="text-xs text-white/70">{name}</p></div>)}</div><p className="mt-4 text-xs text-white/70">Arrivals: pending or confirmed. Departures: checked in.</p>{[...arrivals.map(b => ({ b, type: 'Arrival' })), ...departures.map(b => ({ b, type: 'Departure' }))].map(({ b, type }) => <p key={`${type}-${b.id}`} className="mt-3 break-all border-b border-white/10 pb-3 text-sm">{type} · <a className="underline" href={bookingLink(b)}>{b.id}</a> · Room {b.room_id}</p>)}</> }}</State></div></section></div><section className="mt-6 overflow-hidden rounded-xl bg-white"><div className="flex items-center justify-between p-6"><div><h2 className="font-display text-2xl">Recent bookings</h2><p className="text-xs text-black/50">Latest created bookings</p></div><a href="/admin/bookings" className="text-xs font-semibold text-forest underline">View all</a></div><State resource={bookings}>{data => <BookingRows bookings={[...data].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)).slice(0, 5)}/>}</State></section></>
}
