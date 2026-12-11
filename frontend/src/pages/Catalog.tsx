import { useEffect, useState } from 'react'
import { allItems, api, type Amenity, type Category, type Page, type Room, type Service } from '../api'
import { Footer, Header, Shell, buttonClass, inputClass } from '../components/Layout'
import { RoomCard, roomImage } from '../components/RoomCard'
import { SearchBar } from '../components/SearchBar'
import hero from '../assets/hotel-hero.png'

function useData<T>(load: () => Promise<T>, dependency: string) {
  const [data, setData] = useState<T | null>(null), [error, setError] = useState('')
  useEffect(() => { let alive = true; setData(null); setError(''); load().then(value => { if (alive) setData(value) }).catch(err => { if (alive) setError(err instanceof Error ? err.message : 'Unable to load data') }); return () => { alive = false } }, [dependency]) // eslint-disable-line react-hooks/exhaustive-deps
  return { data, error }
}
function Status({ error, loading }: { error: string; loading: boolean }) { return error ? <p role="alert" className="rounded-lg bg-red-50 p-5 text-red-800">{error}</p> : loading ? <p role="status">Loading…</p> : null }
export function Home() {
  const rooms = useData(() => api<Page<Room>>('/rooms?page=1&page_size=3'), 'home-rooms')
  const services = useData(() => allItems<Service>('/services'), 'home-services')
  return <><section className="relative min-h-[760px] bg-forest text-white"><img src={hero} alt="" className="absolute inset-0 h-full w-full object-cover"/><div className="absolute inset-0 bg-[rgba(15,30,24,.46)]"/><Header dark/><div className="relative mx-auto flex min-h-[760px] max-w-7xl items-center px-6 pb-24 pt-36 lg:px-10"><div className="max-w-3xl"><p className="mb-6 text-xs font-semibold uppercase tracking-[.25em] text-white/75">A quiet sanctuary</p><h1 className="font-display text-5xl leading-[1.04] sm:text-7xl lg:text-[80px]">Your perfect stay<br/>begins here</h1><p className="mt-6 max-w-lg leading-7 text-white/80">Thoughtful hospitality and beautiful spaces. Welcome to a stay designed around you.</p></div></div><div className="absolute inset-x-0 bottom-0 mx-auto max-w-7xl translate-y-1/2 px-6 lg:px-10"><SearchBar/></div></section>
    <section className="px-6 pb-24 pt-52 sm:pt-44 lg:px-10 lg:pt-36"><div className="mx-auto max-w-7xl"><div className="mb-10 flex justify-between gap-4"><div><p className="mb-3 text-xs font-semibold uppercase tracking-[.22em] text-sage">Rest beautifully</p><h2 className="font-display text-4xl md:text-5xl">Rooms with a sense of place</h2></div><a className="text-sm font-semibold text-forest" href="/rooms">View all rooms →</a></div><Status error={rooms.error} loading={!rooms.data}/>{rooms.data && (rooms.data.items.length ? <div className="grid gap-6 lg:grid-cols-3">{rooms.data.items.map(room => <RoomCard key={room.id} room={room} query=""/>)}</div> : <p>No rooms are currently available.</p>)}</div></section>
    <section id="services" className="bg-forest px-6 py-24 text-white lg:px-10"><div className="mx-auto max-w-7xl"><p className="mb-3 text-xs font-semibold uppercase tracking-[.22em] text-gold">Everything you need</p><h2 className="font-display text-4xl">A stay that feels effortless</h2><div className="mt-8"><Status error={services.error} loading={!services.data}/>{services.data && (services.data.length ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{services.data.map(service => <div key={service.id} className="rounded-xl border border-white/20 p-6"><h3 className="font-display text-xl capitalize">{service.type}</h3><p className="mt-2 text-white/75">{service.description}</p><p className="mt-4 text-sm">{service.unit_price} UAH</p></div>)}</div> : <p>No services are currently available.</p>)}</div></div></section><Footer/></>
}
export function Rooms() {
  const query = new URLSearchParams(location.search)
  const queryString = query.toString()
  const rooms = useData(() => api<Page<Room>>(`/rooms?${queryString}`), queryString)
  const amenities = useData(() => allItems<Amenity>('/amenities'), 'amenities')
  const categories = useData(() => allItems<Category>('/room-categories'), 'categories')
  const [min, setMin] = useState(query.get('min_price') || ''), [max, setMax] = useState(query.get('max_price') || '')
  const [selected, setSelected] = useState(query.getAll('amenity_id'))
  function apply(event: React.FormEvent) { event.preventDefault(); const next = new URLSearchParams(location.search); next.delete('amenity_id'); selected.forEach(id => next.append('amenity_id', id)); for (const [key, value] of Object.entries({ min_price: min, max_price: max })) value ? next.set(key, value) : next.delete(key); next.delete('page'); location.href = `/rooms?${next}` }
  function pageUrl(page: number) { const next = new URLSearchParams(location.search); next.set('page', String(page)); return `/rooms?${next}` }
  return <Shell><main className="mx-auto max-w-7xl px-6 py-14 lg:px-10"><p className="text-xs font-semibold uppercase tracking-[.22em] text-sage">Find your space</p><h1 className="mt-3 font-display text-5xl">Rooms & suites</h1><p className="mt-4 text-black/60">Discover our rooms and find the right space for your stay.</p><div className="my-10"><SearchBar/></div><form onSubmit={apply} className="mb-8 grid gap-5 rounded-xl bg-white p-6 sm:grid-cols-2 lg:grid-cols-3"><label className="text-sm">Minimum base price (UAH)<input className={inputClass} type="number" min="0" step="0.01" value={min} onChange={e => setMin(e.target.value)}/></label><label className="text-sm">Maximum base price (UAH)<input className={inputClass} type="number" min="0" step="0.01" value={max} onChange={e => setMax(e.target.value)}/></label><fieldset><legend className="text-sm">Amenities</legend><Status error={amenities.error} loading={!amenities.data}/><div className="mt-2 flex flex-wrap gap-3">{amenities.data?.map(a => <label key={a.id} className="text-sm"><input type="checkbox" checked={selected.includes(a.id)} onChange={e => setSelected(e.target.checked ? [...selected, a.id] : selected.filter(id => id !== a.id))}/> {a.name}</label>)}</div></fieldset><button className={buttonClass}>Apply filters</button><a className="self-center text-sm underline" href="/rooms">Clear filters</a></form><Status error={categories.error} loading={!categories.data}/>{categories.data && <p className="mb-5 text-sm text-black/60">Categories: {categories.data.map(c => c.name).join(', ') || 'None available'}</p>}<Status error={rooms.error} loading={!rooms.data}/>{rooms.data && (rooms.data.items.length ? <><p className="mb-4 text-sm">{rooms.data.total} rooms found</p><div className="grid gap-7 lg:grid-cols-3">{rooms.data.items.map(room => <RoomCard key={room.id} room={room} query={location.search}/>)}</div><div className="mt-8 flex gap-6">{rooms.data.page > 1 && <a href={pageUrl(rooms.data.page - 1)}>← Previous</a>}{rooms.data.page * rooms.data.page_size < rooms.data.total && <a href={pageUrl(rooms.data.page + 1)}>Next →</a>}</div></> : <div className="rounded-xl bg-white p-12 text-center">No rooms match these filters.</div>)}</main></Shell>
}
export function RoomDetail({ id }: { id: string }) {
  const room = useData(() => api<Room>(`/rooms/${encodeURIComponent(id)}`), id)
  const query = new URLSearchParams(location.search)
  const dates = query.get('check_in') && query.get('check_out') ? `${query.get('check_in')} – ${query.get('check_out')}` : 'Choose dates in the catalog to check availability.'
  const [availability, setAvailability] = useState('')
  useEffect(() => {
    const checkIn = query.get('check_in'), checkOut = query.get('check_out')
    if (!checkIn || !checkOut) return
    let active = true
    async function check() {
      const params = new URLSearchParams({ check_in: checkIn!, check_out: checkOut!, page_size: '100' })
      let page = 1
      while (true) {
        params.set('page', String(page))
        const result = await api<Page<Room>>(`/rooms?${params}`)
        if (result.items.some(item => item.id === id)) return 'Available for the selected dates.'
        if (page * result.page_size >= result.total) return 'Not available for the selected dates.'
        page++
      }
    }
    setAvailability('Checking availability…')
    check().then(value => { if (active) setAvailability(value) }).catch(() => { if (active) setAvailability('Unable to check availability.') })
    return () => { active = false }
  }, [id])
  return <Shell><main className="mx-auto max-w-7xl px-6 py-12 lg:px-10"><a href={`/rooms${location.search}`} className="text-sm text-forest">← Back to rooms</a><Status error={room.error} loading={!room.data}/>{room.data && <><p className="mt-8 text-xs uppercase tracking-widest text-sage">{room.data.category.name}</p><h1 className="mt-2 font-display text-5xl">Room {room.data.number}</h1><div className="mt-8 grid gap-8 lg:grid-cols-[2fr_1fr]"><div>{roomImage(room.data) && <img src={roomImage(room.data)} alt="" className="h-[420px] w-full rounded-xl object-cover"/>}<h2 className="mt-10 font-display text-3xl">Your space</h2><p className="mt-4 leading-7">{room.data.description}</p><h2 className="mt-8 font-display text-2xl">Amenities</h2><ul className="mt-4 flex flex-wrap gap-2">{room.data.amenities.map(a => <li key={a.id} className="rounded-full bg-white px-4 py-2 text-sm">{a.name}</li>)}</ul></div><aside className="h-fit rounded-xl bg-white p-7 shadow-sm"><p className="text-2xl font-semibold text-forest">{room.data.category.base_nightly_rate} UAH</p><p className="text-sm text-black/60">Base rate per night</p><p className="mt-6">Up to {room.data.capacity} guests</p><p className="mt-4 text-sm">{dates}</p><p className="mt-2 text-sm" role="status">{availability}</p><a href={`/booking/${room.data.id}${location.search}`} className="mt-6 inline-flex min-h-12 w-full items-center justify-center rounded-lg bg-forest px-6 text-sm font-semibold text-white">Reserve this room</a></aside></div></>}</main></Shell>
}
