import { useState } from 'react'
import { ArrowRight, BedDouble } from 'lucide-react'
import { apiBase, type Room } from '../api'

// The seed paths are placeholders: these are the prototype's category images.
const categoryImages: Record<string, string> = {
  economy: 'https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1400&q=85',
  standard: 'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1400&q=85',
  suite: 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1400&q=85',
}
export function roomImage(room: Room): string | undefined {
  const reference = room.photo_references[0]
  if (!reference || /^\/images\/rooms\/(economy|standard|suite)\.jpg$/i.test(reference)) return categoryImages[room.category.name.toLowerCase()]
  if (/^https?:\/\//i.test(reference)) return reference
  if (reference.startsWith('/')) return new URL(reference, apiBase).href
  return new URL(reference, `${apiBase}/`).href
}
export function RoomImage({ room, className, imageClassName = '' }: { room: Room; className: string; imageClassName?: string }) {
  const image = roomImage(room)
  const [failed, setFailed] = useState<string | undefined>()
  return <div className={`grid place-items-center overflow-hidden bg-sage/20 text-forest/50 ${className}`}>
    {image && image !== failed ? <img src={image} alt="" className={`h-full w-full object-cover ${imageClassName}`} onError={() => setFailed(image)}/> : <BedDouble size={32} aria-label="Room image unavailable"/>}
  </div>
}
export function RoomCard({ room, query }: { room: Room; query: string }) {
  return <article className="group overflow-hidden rounded-xl bg-white shadow-[0_10px_40px_rgba(32,60,50,.08)]"><div className="relative h-64 overflow-hidden bg-sage/20"><RoomImage room={room} className="h-full w-full" imageClassName="transition duration-700 group-hover:scale-105"/><span className="absolute left-4 top-4 rounded-full bg-white px-3 py-1.5 text-xs font-semibold text-forest">{room.category.name}</span></div><div className="p-6"><div className="mb-3 flex justify-between gap-4"><div><h3 className="font-display text-2xl">Room {room.number}</h3><p className="mt-1 text-sm text-black/60">Up to {room.capacity} guests</p></div><p className="text-right font-semibold text-forest">{room.category.base_nightly_rate} UAH<span className="block text-xs font-normal text-black/55">base rate / night</span></p></div><div className="mb-5 flex flex-wrap gap-2">{room.amenities.slice(0, 3).map(a => <span key={a.id} className="rounded-full bg-ivory px-3 py-1 text-xs">{a.name}</span>)}</div><a href={`/rooms/${room.id}${query}`} className="flex items-center justify-between border-t border-black/10 pt-4 text-sm font-semibold text-forest">Explore room <ArrowRight size={17}/></a></div></article>
}
