import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { api, ApiError, type Booking, type LoyaltyTransaction, type Notification, type Page, type User } from '../api'
import { useAuth } from '../auth'
import { Shell, buttonClass, inputClass } from '../components/Layout'
import { handleAreaLink } from '../navigation'

function useCustomerApi() {
  const { token, logout } = useAuth()
  return useCallback(async <T,>(path: string, options: RequestInit = {}) => {
    try { return await api<T>(path, options, token || undefined) }
    catch (error) { if (error instanceof ApiError && error.status === 401) logout(); throw error }
  }, [token, logout])
}

function useResource<T>(path: string, version = 0) {
  const request = useCustomerApi()
  const [data, setData] = useState<T | null>(null), [error, setError] = useState(''), [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    setData(null); setError('')
    request<T>(path).then(value => { if (active) setData(value) }).catch(err => { if (active) setError(err instanceof Error ? err.message : 'Unable to load data.') })
    return () => { active = false }
  }, [path, version, attempt, request])
  return { data, setData, error, retry: () => setAttempt(n => n + 1) }
}

function Loading({ error, retry }: { error: string; retry: () => void }) {
  return error ? <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-800">{error} <button onClick={retry} className="underline">Retry</button></p> : <p role="status">Loading…</p>
}

const links = [['Overview', '/account'], ['My bookings', '/account/bookings'], ['Loyalty', '/account/loyalty'], ['Notifications', '/account/notifications'], ['Profile', '/account/profile']]
const dateTime = (value: string) => new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Kyiv' }).format(new Date(value))
const todayKyiv = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
function kyivNow() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date())
  const get = (name: string) => parts.find(part => part.type === name)?.value || ''
  return `${get('year')}-${get('month')}-${get('day')}T${get('hour')}:${get('minute')}`
}
const card = 'rounded-xl bg-white p-6 shadow-[0_10px_40px_rgba(32,60,50,.06)]'

export function Account({ path }: { path: string }) {
  const { user, loading, error, retry } = useAuth()
  if (loading) return <Shell><main className="p-12" role="status">Loading…</main></Shell>
  if (error) return <Shell><main className="p-12"><Loading error={error} retry={retry}/></main></Shell>
  if (!user) return <Shell><main className="min-h-[60vh] p-12"><p>Please sign in to access your account.</p><a className={`${buttonClass} mt-5`} href={`/signin?next=${encodeURIComponent(location.pathname + location.search)}`}>Sign in</a></main></Shell>
  if (user.role !== 'Customer') return <Shell><main className="min-h-[60vh] p-12">Customer access required.</main></Shell>
  let content
  if (path === '/account') content = <Dashboard/>
  else if (path === '/account/bookings') content = <Bookings/>
  else if (path.startsWith('/account/bookings/')) content = <BookingDetail key={path} id={path.slice('/account/bookings/'.length)}/>
  else if (path === '/account/loyalty') content = <Loyalty/>
  else if (path === '/account/notifications') content = <Notifications/>
  else if (path === '/account/profile') content = <Profile/>
  else content = <p>Account page not found.</p>
  return <Shell><main onClick={event => { handleAreaLink(event, '/account') }} className="mx-auto min-h-[70vh] max-w-7xl px-6 py-12 lg:px-10"><p className="text-xs font-semibold uppercase tracking-[.2em] text-sage">Your HotelHub account</p><h1 className="mt-2 font-display text-5xl">Welcome, {user.name}</h1><div className="mt-10 grid gap-8 lg:grid-cols-[220px_1fr]"><nav aria-label="Account" className="flex h-fit flex-wrap gap-2 rounded-xl bg-white p-4 lg:flex-col">{links.map(([label, href]) => <a key={href} href={href} aria-current={path === href || (href === '/account/bookings' && path.startsWith(href + '/')) ? 'page' : undefined} className={`rounded-lg px-4 py-3 text-sm ${path === href || (href === '/account/bookings' && path.startsWith(href + '/')) ? 'bg-forest text-white' : 'hover:bg-ivory'}`}>{label}</a>)}</nav><div className="min-w-0">{content}</div></div></main></Shell>
}

function Dashboard() {
  const { user } = useAuth()
  const bookings = useResource<Page<Booking>>('/bookings?page=1&page_size=100')
  const loyalty = useResource<{ balance: number }>('/loyalty')
  const notices = useResource<Page<Notification>>('/notifications?page=1&page_size=5')
  const [more, setMore] = useState<Booking[] | null>(null)
  const request = useCustomerApi()
  const [moreError, setMoreError] = useState('')
  useEffect(() => {
    if (!bookings.data) return
    let active = true
    setMore(null); setMoreError('')
    async function load() {
      const first = bookings.data!
      const pages = await Promise.all(Array.from({ length: Math.max(0, Math.ceil(first.total / first.page_size) - 1) }, (_, i) => request<Page<Booking>>(`/bookings?page=${i + 2}&page_size=100`)))
      return [...first.items, ...pages.flatMap(page => page.items)]
    }
    load().then(rows => { if (active) setMore(rows) }).catch(err => { if (active) setMoreError(err instanceof Error ? err.message : 'Unable to load bookings') })
    return () => { active = false }
  }, [bookings.data, request])
  const upcoming = more?.filter(b => ['Pending', 'Confirmed', 'CheckedIn'].includes(b.status) && b.check_out >= todayKyiv()).sort((a, b) => a.check_in.localeCompare(b.check_in))
  return <div className="space-y-6"><section className={card}><h2 className="font-display text-2xl">Your account</h2><p className="mt-3">{user?.name}</p><p className="text-sm text-black/60">{user?.email}</p></section><div className="grid gap-6 md:grid-cols-2"><section className={card}><h2 className="font-display text-2xl">Upcoming bookings</h2>{bookings.error || moreError ? <Loading error={bookings.error || moreError} retry={bookings.retry}/> : !upcoming ? <Loading error="" retry={bookings.retry}/> : upcoming.length ? <ul className="mt-4 space-y-3">{upcoming.slice(0, 3).map(b => <li key={b.id}><a className="text-forest underline" href={`/account/bookings/${b.id}`}>{b.check_in} – {b.check_out} · {b.status}</a></li>)}</ul> : <p className="mt-4">No upcoming bookings.</p>}<a href="/account/bookings" className="mt-4 inline-block text-sm underline">View bookings</a></section><section className={card}><h2 className="font-display text-2xl">Loyalty points</h2>{loyalty.data ? <p className="mt-4 text-3xl font-semibold text-forest">{loyalty.data.balance}</p> : <Loading error={loyalty.error} retry={loyalty.retry}/>}<a href="/account/loyalty" className="mt-4 inline-block text-sm underline">View transactions</a></section></div><section className={card}><h2 className="font-display text-2xl">Recent notifications</h2>{notices.data ? notices.data.items.length ? <ul className="mt-4 space-y-4">{notices.data.items.map(item => <li key={item.id} className="text-sm">{item.message} <span className="text-black/50">· {dateTime(item.created_at)}{!item.read_at && ' · Unread'}</span></li>)}</ul> : <p className="mt-4">No notifications yet.</p> : <Loading error={notices.error} retry={notices.retry}/>}<a className="mt-4 inline-block text-sm underline" href="/account/notifications">View notifications</a></section></div>
}

function Pagination<T>({ data, page, setPage }: { data: Page<T>; page: number; setPage: (page: number) => void }) {
  return <div className="mt-6 flex items-center gap-4 text-sm"><button type="button" className="underline disabled:opacity-30" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span><button type="button" className="underline disabled:opacity-30" disabled={page * data.page_size >= data.total} onClick={() => setPage(page + 1)}>Next</button></div>
}

function Bookings() {
  const [status, setStatus] = useState(''), [page, setPage] = useState(1)
  const query = new URLSearchParams({ page: String(page), page_size: '10' }); if (status) query.set('status', status)
  const result = useResource<Page<Booking>>(`/bookings?${query}`)
  return <section className={card}><div className="flex flex-wrap items-center justify-between gap-4"><h2 className="font-display text-3xl">My bookings</h2><label className="text-sm">Status <select className="ml-2 rounded-lg border border-black/15 p-2" value={status} onChange={e => { setStatus(e.target.value); setPage(1) }}><option value="">All</option>{['Pending', 'Confirmed', 'CheckedIn', 'Completed', 'Cancelled'].map(s => <option key={s}>{s}</option>)}</select></label></div>{result.data ? result.data.items.length ? <><ul className="mt-5 divide-y divide-black/10">{result.data.items.map(b => <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 py-5"><div><p className="break-all text-sm font-semibold">Booking {b.id}</p><p className="mt-1 text-sm text-black/60">{b.check_in} – {b.check_out} · {b.status} · {b.total} {b.currency}</p></div><a className="text-sm font-semibold text-forest underline" href={`/account/bookings/${b.id}`}>View details</a></li>)}</ul><Pagination data={result.data} page={page} setPage={setPage}/></> : <p className="mt-5">No bookings found.</p> : <div className="mt-5"><Loading error={result.error} retry={result.retry}/></div>}</section>
}

function BookingDetail({ id }: { id: string }) {
  const [version, setVersion] = useState(0)
  const result = useResource<Booking>(`/bookings/${encodeURIComponent(id)}`, version)
  const notices = useResource<Page<Notification>>('/notifications?page=1&page_size=3', version)
  const request = useCustomerApi()
  const [dialog, setDialog] = useState<'cancel' | 'extend' | null>(null)
  const [newDate, setNewDate] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false), [uncertain, setUncertain] = useState(false)
  const lock = useRef(false)
  async function mutate(event: FormEvent) {
    event.preventDefault()
    if (lock.current || !dialog || !result.data || uncertain) return
    if (dialog === 'extend' && (!newDate || newDate <= result.data.check_out || newDate <= todayKyiv())) { setError('Choose a date later than the current check-out and today in Kyiv.'); return }
    lock.current = true; setBusy(true); setError('')
    try {
      const updated = await request<Booking>(`/bookings/${encodeURIComponent(id)}/${dialog}`, { method: 'POST', ...(dialog === 'extend' ? { body: JSON.stringify({ check_out: newDate }) } : {}) })
      result.setData(updated); setDialog(null); setVersion(n => n + 1)
    } catch (err) {
      if (!(err instanceof ApiError) || err.status >= 500) { setUncertain(true); setError('The result could not be verified. Refresh the booking before trying again.') }
      else setError(err.message)
    } finally { lock.current = false; setBusy(false) }
  }
  if (!result.data) return <Loading error={result.error} retry={result.retry}/>
  const booking = result.data
  const canCancel = ['Pending', 'Confirmed'].includes(booking.status) && !booking.checked_in_at && kyivNow() < `${booking.check_in}T14:00`
  const canExtend = ['Pending', 'Confirmed', 'CheckedIn'].includes(booking.status)
  const timestamps: [string, string | null][] = [['Created', booking.created_at], ['Updated', booking.updated_at], ['Confirmed', booking.confirmed_at], ['Checked in', booking.checked_in_at], ['Completed', booking.completed_at], ['Cancelled', booking.cancelled_at]]
  return <div className="space-y-6"><section className={card}><a href="/account/bookings" className="text-sm underline">← My bookings</a><h2 className="mt-5 break-all font-display text-3xl">Booking {booking.id}</h2><p className="mt-3">{booking.status} · {booking.check_in} – {booking.check_out}</p><p className="mt-2 break-all text-sm text-black/60">Room ID: {booking.room_id}</p><p className="mt-4 text-xl font-semibold text-forest">{booking.total} {booking.currency}</p><div className="mt-6 flex flex-wrap gap-3">{canCancel && <button type="button" className="rounded-lg border border-forest/30 px-5 py-3 text-sm font-semibold" onClick={() => { setError(''); setDialog('cancel') }}>Cancel booking</button>}{canExtend && <button type="button" className={buttonClass} onClick={() => { setError(''); setDialog('extend') }}>Extend stay</button>}</div></section><section className={card}><h2 className="font-display text-2xl">Price details</h2><p className="mt-4 text-sm">Strategy: {booking.pricing_strategy}</p><h3 className="mt-5 font-semibold">Nightly rates</h3><ul className="mt-2 space-y-2 text-sm">{booking.nightly_rates.map(night => <li key={night.date} className="flex justify-between gap-3"><span>{night.date}</span><span>{night.rate} {booking.currency}</span></li>)}</ul><p className="mt-4 flex justify-between text-sm"><span>Room subtotal</span><span>{booking.room_subtotal} {booking.currency}</span></p><h3 className="mt-5 font-semibold">Services</h3>{booking.services.length ? <ul className="mt-2 space-y-2 text-sm">{booking.services.map(item => <li key={item.service_id} className="flex justify-between gap-3"><span>{item.description} ({item.type}) · {item.quantity} × {item.unit_price} {booking.currency}</span><span>{item.line_total} {booking.currency}</span></li>)}</ul> : <p className="mt-2 text-sm">No services selected.</p>}<p className="mt-5 flex justify-between border-t border-black/10 pt-4 font-semibold"><span>Total</span><span>{booking.total} {booking.currency}</span></p></section><section className={card}><h2 className="font-display text-2xl">Booking history</h2><dl className="mt-4 space-y-2 text-sm">{timestamps.map(([label, value]) => <div key={label} className="flex justify-between gap-4"><dt>{label}</dt><dd>{value ? `${dateTime(value)} Kyiv` : '—'}</dd></div>)}</dl></section><section className={card}><h2 className="font-display text-2xl">Recent notifications</h2>{notices.data ? notices.data.items.length ? <ul className="mt-4 space-y-3 text-sm">{notices.data.items.map(n => <li key={n.id}>{n.message} · {dateTime(n.created_at)}</li>)}</ul> : <p className="mt-4">No notifications yet.</p> : <Loading error={notices.error} retry={notices.retry}/>}</section>{dialog && <div className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-5" role="dialog" aria-modal="true" aria-labelledby="booking-dialog-title"><form onSubmit={mutate} className="w-full max-w-md rounded-xl bg-white p-7 shadow-xl"><h2 id="booking-dialog-title" className="font-display text-3xl">{dialog === 'cancel' ? 'Cancel this booking?' : 'Extend your stay'}</h2>{dialog === 'cancel' ? <p className="mt-4 text-sm">Confirm that you want to cancel this booking.</p> : <label className="mt-4 block text-sm">New check-out date<input type="date" className={inputClass} min={booking.check_out > todayKyiv() ? booking.check_out : todayKyiv()} required value={newDate} onChange={e => setNewDate(e.target.value)}/></label>}{dialog === 'extend' && <p className="mt-3 text-sm text-black/60">The server will calculate the updated total.</p>}{error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}<div className="mt-7 flex flex-wrap justify-end gap-3"><button type="button" className="rounded-lg border border-black/15 px-5 py-3 text-sm" disabled={busy} onClick={() => { setDialog(null); if (uncertain) location.reload() }}>Close</button><button className={buttonClass} disabled={busy || uncertain}>{busy ? 'Please wait…' : dialog === 'cancel' ? 'Confirm cancellation' : 'Extend stay'}</button></div></form></div>}</div>
}

function Loyalty() {
  const [page, setPage] = useState(1)
  const balance = useResource<{ balance: number }>('/loyalty')
  const history = useResource<Page<LoyaltyTransaction>>(`/loyalty/transactions?page=${page}&page_size=10`)
  return <div className="space-y-6"><section className={card}><h2 className="font-display text-3xl">Loyalty points</h2>{balance.data ? <p className="mt-4 text-4xl font-semibold text-forest">{balance.data.balance} points</p> : <Loading error={balance.error} retry={balance.retry}/>}<p className="mt-4 text-sm text-black/60">Earn 5% of each completed booking total, rounded down to whole points.</p></section><section className={card}><h2 className="font-display text-2xl">Transaction history</h2>{history.data ? history.data.items.length ? <><ul className="mt-4 divide-y divide-black/10">{history.data.items.map(t => <li key={t.id} className="flex flex-wrap justify-between gap-3 py-4 text-sm"><span><a className="underline" href={`/account/bookings/${t.booking_id}`}>Booking {t.booking_id}</a><br/><span className="text-black/60">{dateTime(t.created_at)} Kyiv</span></span><span>{t.points} points</span></li>)}</ul><Pagination data={history.data} page={page} setPage={setPage}/></> : <p className="mt-4">No loyalty transactions yet.</p> : <Loading error={history.error} retry={history.retry}/>}</section></div>
}

function Notifications() {
  const [page, setPage] = useState(1), [unread, setUnread] = useState(false), [version, setVersion] = useState(0)
  const result = useResource<Page<Notification>>(`/notifications?page=${page}&page_size=10${unread ? '&unread=true' : ''}`, version)
  const request = useCustomerApi(), lock = useRef(false)
  const [busy, setBusy] = useState(''), [error, setError] = useState('')
  async function mark(id: string) {
    if (lock.current) return
    lock.current = true; setBusy(id); setError('')
    try { await request<Notification>(`/notifications/${encodeURIComponent(id)}/read`, { method: 'PATCH' }); if (unread && page > 1 && result.data?.items.length === 1) setPage(page - 1); else setVersion(n => n + 1) }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to update notification.') }
    finally { lock.current = false; setBusy('') }
  }
  return <section className={card}><div className="flex flex-wrap items-center justify-between gap-4"><h2 className="font-display text-3xl">Notifications</h2><label className="text-sm"><input type="checkbox" checked={unread} onChange={e => { setUnread(e.target.checked); setPage(1) }}/> Unread only</label></div>{error && <p role="alert" className="mt-4 text-red-700">{error}</p>}{result.data ? result.data.items.length ? <><ul className="mt-4 divide-y divide-black/10">{result.data.items.map(n => <li key={n.id} className="flex flex-wrap items-center justify-between gap-3 py-5"><div><p>{n.message}</p><p className="mt-1 text-sm text-black/60">{dateTime(n.created_at)} Kyiv · {n.read_at ? 'Read' : 'Unread'}</p></div>{!n.read_at && <button type="button" disabled={!!busy} onClick={() => mark(n.id)} className="text-sm font-semibold text-forest underline disabled:opacity-50">{busy === n.id ? 'Saving…' : 'Mark as read'}</button>}</li>)}</ul><Pagination data={result.data} page={page} setPage={setPage}/></> : <p className="mt-4">No notifications found.</p> : <Loading error={result.error} retry={result.retry}/>}</section>
}

function Profile() {
  const result = useResource<User>('/profile')
  return result.data ? <ProfileForm initial={result.data}/> : <Loading error={result.error} retry={result.retry}/>
}
function ProfileForm({ initial }: { initial: User }) {
  const [name, setName] = useState(initial.name), [email, setEmail] = useState(initial.email), [error, setError] = useState(''), [saved, setSaved] = useState(false), [busy, setBusy] = useState(false)
  const lock = useRef(false), request = useCustomerApi(), { updateUser } = useAuth()
  async function save(event: FormEvent) {
    event.preventDefault(); if (lock.current) return
    if (!name.trim()) { setError('Enter your name.'); return }
    lock.current = true; setBusy(true); setSaved(false); setError('')
    try { const updated = await request<User>('/profile', { method: 'PATCH', body: JSON.stringify({ name: name.trim(), email: email.trim() }) }); updateUser(updated); setName(updated.name); setEmail(updated.email); setSaved(true) }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to update profile.') }
    finally { lock.current = false; setBusy(false) }
  }
  return <section className={card}><h2 className="font-display text-3xl">Profile</h2><form onSubmit={save} className="mt-6 max-w-lg space-y-5"><label className="block text-sm">Name<input className={inputClass} required maxLength={200} value={name} onChange={e => { setName(e.target.value); setSaved(false) }}/></label><label className="block text-sm">Email<input className={inputClass} required type="email" maxLength={320} value={email} onChange={e => { setEmail(e.target.value); setSaved(false) }}/></label>{error && <p role="alert" className="text-sm text-red-700">{error}</p>}{saved && <p role="status" className="text-sm text-forest">Profile updated.</p>}<button className={buttonClass} disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button></form></section>
}
