import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Check, Minus, Plus } from 'lucide-react'
import { allItems, api, ApiError, type Booking, type BookingInput, type Quote, type Room, type Service } from '../api'
import { useAuth } from '../auth'
import { Shell, buttonClass, inputClass } from '../components/Layout'
import { roomImage } from '../components/RoomCard'

function message(error: unknown): string {
  if (!(error instanceof ApiError)) return 'Unable to reach the server. Please check your connection.'
  switch (error.status) {
    case 401: return 'Your session has expired. Please sign in again.'
    case 403: return 'Only customer accounts can make bookings.'
    case 404: return `The room or a selected service is no longer available. ${error.message}`
    case 409: return `This room is unavailable for the selected dates. ${error.message}`
    case 422: return `Please check the dates and selected services. ${error.message}`
    default: return error.message
  }
}

function Success({ booking }: { booking: Booking }) {
  return <div className="grid min-h-screen place-items-center bg-ivory px-6 text-center"><div className="max-w-lg"><span className="mx-auto grid size-20 place-items-center rounded-full bg-forest text-white"><Check size={36}/></span><p className="mt-8 break-all text-xs font-semibold uppercase tracking-[.2em] text-sage">Booking {booking.id}</p><h1 className="mt-3 font-display text-5xl">Booking request received</h1><p className="mt-5 leading-7 text-black/60">Your booking is {booking.status}. It awaits administrator confirmation.</p><dl className="mt-6 space-y-2 rounded-xl bg-white p-6 text-left"><div className="flex justify-between gap-4"><dt>Stay</dt><dd>{booking.check_in} – {booking.check_out}</dd></div><div className="flex justify-between gap-4"><dt>Total</dt><dd>{booking.total} {booking.currency}</dd></div><div className="flex justify-between gap-4"><dt>Status</dt><dd>{booking.status}</dd></div></dl><a href={`/account/bookings/${booking.id}`} className={`${buttonClass} mt-8`}>View my booking</a> <a href="/account" className="ml-4 inline-block underline">My account</a></div></div>
}

export function BookingPage({ id }: { id: string }) {
  const { user, loading, error, retry } = useAuth()
  const next = encodeURIComponent(location.pathname + location.search)
  if (loading) return <Shell><main className="mx-auto max-w-6xl p-12" role="status">Loading…</main></Shell>
  if (error) return <Shell><main className="mx-auto max-w-6xl p-12" role="alert">{error} <button className="underline" onClick={retry}>Retry</button></main></Shell>
  if (!user) return <Shell><main className="mx-auto min-h-[60vh] max-w-6xl p-12"><h1 className="font-display text-4xl">Sign in to continue</h1><p className="mt-4">Your room and dates will be saved for your return.</p><a className={`${buttonClass} mt-6`} href={`/signin?next=${next}`}>Sign in</a> <a className="ml-4 underline" href={`/signup?next=${next}`}>Create account</a></main></Shell>
  if (user.role !== 'Customer') return <Shell><main className="mx-auto min-h-[60vh] max-w-6xl p-12">Only customer accounts can make bookings.</main></Shell>
  return <BookingForm id={id}/>
}

function BookingForm({ id }: { id: string }) {
  const { user, token, logout } = useAuth()
  const params = new URLSearchParams(location.search)
  const [checkIn, setCheckIn] = useState(params.get('check_in') || '')
  const [checkOut, setCheckOut] = useState(params.get('check_out') || '')
  const [room, setRoom] = useState<Room | null>(null)
  const [services, setServices] = useState<Service[] | null>(null)
  const [loadError, setLoadError] = useState('')
  const [quantities, setQuantities] = useState<Record<string, number>>({})
  const [quote, setQuote] = useState<{ key: string; value: Quote } | null>(null)
  const [quoteError, setQuoteError] = useState('')
  const [quoteLoading, setQuoteLoading] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [uncertain, setUncertain] = useState(false)
  const [booking, setBooking] = useState<Booking | null>(null)
  const [retry, setRetry] = useState(0)
  const busy = useRef(false)
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
  const validDates = !!checkIn && !!checkOut && checkIn >= today && checkOut > checkIn
  const input: BookingInput = { room_id: id, check_in: checkIn, check_out: checkOut, services: Object.entries(quantities).filter(([, quantity]) => quantity > 0).map(([service_id, quantity]) => ({ service_id, quantity })) }
  const inputKey = JSON.stringify(input)

  useEffect(() => {
    let active = true
    Promise.all([api<Room>(`/rooms/${encodeURIComponent(id)}`), allItems<Service>('/services')]).then(([value, items]) => { if (active) { setRoom(value); setServices(items); setLoadError('') } }).catch(err => { if (active) setLoadError(message(err)) })
    return () => { active = false }
  }, [id, retry])

  useEffect(() => {
    const current = new URLSearchParams(location.search)
    checkIn ? current.set('check_in', checkIn) : current.delete('check_in')
    checkOut ? current.set('check_out', checkOut) : current.delete('check_out')
    history.replaceState(null, '', `${location.pathname}?${current}`)
  }, [checkIn, checkOut])

  useEffect(() => {
    setQuote(null); setQuoteError('')
    if (!validDates || !token || !room || !services) { setQuoteLoading(false); return }
    let active = true
    const controller = new AbortController()
    setQuoteLoading(true)
    api<Quote>('/bookings/preview', { method: 'POST', body: inputKey, signal: controller.signal }, token).then(value => { if (active) setQuote({ key: inputKey, value }) }).catch(err => { if (active) { setQuoteError(message(err)); if (err instanceof ApiError && err.status === 401) logout() } }).finally(() => { if (active) setQuoteLoading(false) })
    return () => { active = false; controller.abort() }
  }, [inputKey, token, room, services, validDates, retry, logout])

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy.current || !token || !quote || quote.key !== inputKey || quoteLoading || !validDates || uncertain) return
    busy.current = true; setSubmitting(true); setSubmitError('')
    try {
      const result = await api<Booking>('/bookings', { method: 'POST', body: inputKey }, token, 201)
      setBooking(result)
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) logout()
      if (!(err instanceof ApiError) || err.status >= 500 || (err.status >= 200 && err.status < 300)) {
        setUncertain(true)
        setSubmitError('The booking result could not be verified. Do not submit again until you have checked with the hotel.')
      } else setSubmitError(message(err))
    } finally { busy.current = false; setSubmitting(false) }
  }
  if (booking) return <Success booking={booking}/>
  return <Shell><main className="mx-auto max-w-6xl px-6 py-12"><a href={`/rooms/${encodeURIComponent(id)}${location.search}`} className="mb-8 inline-block text-sm text-black/60">← Back to room</a><form onSubmit={submit} className="grid gap-12 lg:grid-cols-[1fr_400px]"><div><p className="text-xs font-semibold uppercase tracking-[.2em] text-sage">Complete your stay</p><h1 className="mt-2 font-display text-5xl">Your booking</h1>{loadError && <p role="alert" className="mt-6 text-red-700">{loadError} <button type="button" className="underline" onClick={() => setRetry(n => n + 1)}>Retry</button></p>}{!room && !loadError && <p role="status" className="mt-6">Loading room and services…</p>}<fieldset disabled={submitting || uncertain}><section className="mt-10 rounded-xl bg-white p-7"><h2 className="font-display text-2xl">Stay details</h2><div className="mt-5 grid gap-4 sm:grid-cols-2"><label className="text-sm">Check in<input className={inputClass} type="date" min={today} value={checkIn} onChange={e => setCheckIn(e.target.value)} required/></label><label className="text-sm">Check out<input className={inputClass} type="date" min={checkIn || today} value={checkOut} onChange={e => setCheckOut(e.target.value)} required/></label></div>{(checkIn || checkOut) && !validDates && <p className="mt-3 text-sm text-red-700">Choose a check-in date from today in Kyiv and a later check-out date.</p>}</section><section className="mt-5 rounded-xl bg-white p-7"><h2 className="font-display text-2xl">Customer details</h2><p className="mt-4 text-sm">{user?.name} · {user?.email}</p></section><section className="mt-5 rounded-xl bg-white p-7"><h2 className="font-display text-2xl">Make it yours</h2><p className="mt-1 text-sm text-black/60">Choose optional services and quantities.</p><div className="mt-5 divide-y divide-black/10">{services?.length === 0 && <p>No additional services are currently available.</p>}{services?.map(service => { const quantity = quantities[service.id] || 0; return <div key={service.id} className="flex items-center gap-4 py-5"><div className="flex-1"><p className="font-medium capitalize">{service.type}</p><p className="text-sm text-black/60">{service.description} · {service.unit_price} UAH each</p></div><div className="flex items-center gap-3"><button type="button" aria-label={`Remove one ${service.type}`} disabled={quantity === 0} onClick={() => setQuantities({ ...quantities, [service.id]: quantity - 1 })} className="grid size-8 place-items-center rounded-full border border-black/20 disabled:opacity-40"><Minus size={14}/></button><span aria-label={`${service.type} quantity`}>{quantity}</span><button type="button" aria-label={`Add one ${service.type}`} disabled={quantity >= 1000} onClick={() => setQuantities({ ...quantities, [service.id]: quantity + 1 })} className="grid size-8 place-items-center rounded-full border border-black/20"><Plus size={14}/></button></div></div> })}</div></section></fieldset></div><aside className="h-fit rounded-xl bg-forest p-7 text-white lg:sticky lg:top-6">{room && <>{roomImage(room) && <img src={roomImage(room)} alt="" className="h-44 w-full rounded-lg object-cover"/>}<p className="mt-5 text-xs uppercase tracking-widest text-gold">{room.category.name}</p><h2 className="font-display text-2xl">Room {room.number}</h2></>}<div className="my-5 border-y border-white/15 py-5 text-sm text-white/80">{checkIn || 'Check in'} – {checkOut || 'Check out'}</div>{quoteLoading && <p role="status">Calculating your quote…</p>}{quoteError && <p role="alert" className="text-sm text-white">{quoteError} <button type="button" className="underline" onClick={() => setRetry(n => n + 1)}>Retry</button></p>}{quote && quote.key === inputKey && <div className="space-y-3 text-sm"><p>Pricing strategy: {quote.value.pricing_strategy}</p><h3 className="font-semibold">Nightly rates</h3>{quote.value.nightly_rates.map(night => <p key={night.date} className="flex justify-between gap-4"><span>{night.date}</span><span>{night.rate} UAH</span></p>)}<p className="flex justify-between gap-4"><span>Room subtotal</span><span>{quote.value.room_subtotal} UAH</span></p>{quote.value.services.map(service => <p key={service.service_id} className="flex justify-between gap-4"><span>{service.description} × {service.quantity}</span><span>{service.line_total} UAH</span></p>)}<p className="flex justify-between border-t border-white/15 pt-4 text-lg font-semibold"><span>Total</span><span>{quote.value.total} {quote.value.currency}</span></p></div>}<p className="mt-5 text-xs text-white/70">This quote does not reserve a room or guarantee the final price.</p>{submitError && <p role="alert" className="mt-4 text-sm">{submitError}</p>}<button disabled={!quote || quote.key !== inputKey || quoteLoading || submitting || uncertain || !validDates} className="mt-5 min-h-12 w-full rounded-lg bg-gold px-6 text-sm font-semibold text-forest disabled:opacity-50">{submitting ? 'Submitting…' : 'Submit booking request'}</button></aside></form></main></Shell>
}
