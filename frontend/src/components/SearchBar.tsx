import { Search, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { buttonClass } from './Layout'
import { DateRangePicker } from './DateRangePicker'
import { validStay } from '../stayDates'

export function SearchBar({ initial = new URLSearchParams(location.search) }: { initial?: URLSearchParams }) {
  const [dates, setDates] = useState({ checkIn: initial.get('check_in') || '', checkOut: initial.get('check_out') || '' })
  const { checkIn, checkOut } = dates
  const [capacity, setCapacity] = useState(initial.get('capacity') || '')
  const [error, setError] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if ((checkIn || checkOut) && !validStay(dates)) {
      setError('Choose a check-in date from today in Kyiv and a later check-out date.')
      return
    }
    const query = new URLSearchParams(location.pathname === '/rooms' ? location.search : '')
    for (const [key, value] of Object.entries({ check_in: checkIn, check_out: checkOut, capacity })) value ? query.set(key, value) : query.delete(key)
    query.delete('page')
    location.href = `/rooms?${query}`
  }
  return <form onSubmit={submit} className="rounded-xl bg-white p-2 text-charcoal shadow-[0_18px_60px_rgba(22,40,32,.18)]">
    <div className="grid sm:grid-cols-2 lg:grid-cols-[1fr_1fr_.8fr_auto]">
      <DateRangePicker search value={dates} onChange={range => { setDates(range); setError('') }}/>
      <label className="flex min-h-18 items-center gap-3 px-4"><Users size={19} className="text-sage"/><span className="flex-1"><span className="block text-[10px] font-semibold uppercase tracking-widest text-black/55">Guests</span><input aria-label="Minimum guests" type="number" min="1" value={capacity} onChange={event => setCapacity(event.target.value)} className="mt-1 w-full bg-transparent text-sm" placeholder="Any"/></span></label>
      <button className={buttonClass}><Search size={18}/>Search rooms</button>
    </div>
    {error && <p role="alert" className="px-4 pb-2 text-sm text-red-700">{error}</p>}
  </form>
}
