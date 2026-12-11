import { CalendarDays, Search, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { buttonClass } from './Layout'

export function SearchBar({ initial = new URLSearchParams(location.search) }: { initial?: URLSearchParams }) {
  const [checkIn, setCheckIn] = useState(initial.get('check_in') || '')
  const [checkOut, setCheckOut] = useState(initial.get('check_out') || '')
  const [capacity, setCapacity] = useState(initial.get('capacity') || '')
  const [error, setError] = useState('')
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
  function submit(event: FormEvent) {
    event.preventDefault()
    if ((!!checkIn !== !!checkOut) || (checkIn && checkOut <= checkIn)) { setError('Select both dates, with check-out after check-in.'); return }
    const query = new URLSearchParams(location.pathname === '/rooms' ? location.search : '')
    for (const [key, value] of Object.entries({ check_in: checkIn, check_out: checkOut, capacity })) value ? query.set(key, value) : query.delete(key)
    query.delete('page')
    location.href = `/rooms?${query}`
  }
  return <form onSubmit={submit} className="rounded-xl bg-white p-2 text-charcoal shadow-[0_18px_60px_rgba(22,40,32,.18)]"><div className="grid sm:grid-cols-2 lg:grid-cols-[1fr_1fr_.8fr_auto]">{([['Check in', checkIn, setCheckIn], ['Check out', checkOut, setCheckOut]] as const).map(([label, value, set]) => <label key={label} className="flex min-h-18 items-center gap-3 border-b border-black/10 px-4 lg:border-b-0 lg:border-r"><CalendarDays size={19} className="text-sage"/><span className="min-w-0 flex-1"><span className="block text-[10px] font-semibold uppercase tracking-widest text-black/55">{label}</span><input className="mt-1 w-full bg-transparent text-sm" type="date" min={label === 'Check in' ? today : checkIn || today} value={value} onChange={event => set(event.target.value)}/></span></label>)}<label className="flex min-h-18 items-center gap-3 px-4"><Users size={19} className="text-sage"/><span className="flex-1"><span className="block text-[10px] font-semibold uppercase tracking-widest text-black/55">Guests</span><input aria-label="Minimum guests" type="number" min="1" value={capacity} onChange={event => setCapacity(event.target.value)} className="mt-1 w-full bg-transparent text-sm" placeholder="Any"/></span></label><button className={buttonClass}><Search size={18}/>Search rooms</button></div>{error && <p role="alert" className="px-4 pb-2 text-sm text-red-700">{error}</p>}</form>
}
