import { useState, type ReactNode } from 'react'
import { LayoutDashboard, Leaf, Menu, X } from 'lucide-react'
import { useAuth } from '../auth'
import { handleAreaLink } from '../navigation'

export function Header({ dark = false }: { dark?: boolean }) {
  const [open, setOpen] = useState(false)
  const { user, loading, signOutToHome } = useAuth()
  const dashboard = user?.role === 'Administrator' && (
    <a href="/admin" onClick={event => handleAreaLink(event, '/admin')}
      className="flex items-center gap-2 font-semibold hover:underline">
      <LayoutDashboard size={18} aria-hidden="true"/>Dashboard
    </a>
  )
  return <header className={`absolute inset-x-0 top-0 z-30 ${dark ? 'text-white' : 'text-charcoal'}`}>
    <div className="mx-auto flex h-24 max-w-7xl items-center justify-between px-6 lg:px-10">
      <a href="/" className="flex items-center gap-3"><span className="grid size-9 place-items-center rounded-full border border-current/30"><Leaf size={17}/></span><span className="font-display text-xl">HotelHub</span></a>
      <nav className="hidden items-center gap-8 text-sm md:flex"><a href="/rooms">Rooms</a><a href="/#services">Services</a></nav>
      <div className="hidden items-center gap-4 text-sm md:flex">{loading ? 'Loading…' : user ? <>{user.role === 'Customer' ? <a href="/account">{user.name} · My account</a> : <><span className="hidden max-w-40 truncate lg:block">{user.name}</span>{dashboard}</>}<button onClick={signOutToHome}>Sign out</button></> : <a href="/signin">Sign in</a>}<a className={`rounded-lg px-6 py-3 font-semibold ${dark ? 'bg-white text-forest' : 'bg-forest text-white'}`} href="/rooms">Explore rooms</a></div>
      <button className="md:hidden" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <X/> : <Menu/>}</button>
    </div>{open && <nav className="mx-5 space-y-4 rounded-xl bg-white p-5 text-charcoal shadow-xl md:hidden"><a className="block" href="/rooms">Rooms</a><a className="block" href="/#services">Services</a>{user?.role === 'Customer' && <a className="block" href="/account">My account</a>}{dashboard}{user ? <button onClick={signOutToHome}>Sign out</button> : <a className="block" href="/signin">Sign in</a>}</nav>}
  </header>
}
export function Footer() { return <footer className="bg-[#172d25] px-6 py-14 text-white lg:px-10"><div className="mx-auto flex max-w-7xl flex-col justify-between gap-6 sm:flex-row"><div><p className="font-display text-2xl">HotelHub</p><p className="mt-3 text-sm text-white/60">Thoughtful stays and warm hospitality.</p></div><a className="text-sm" href="/rooms">Rooms & suites</a></div></footer> }
export function Shell({ children }: { children: ReactNode }) { return <><div className="relative h-24"><Header/></div>{children}<Footer/></> }
export const inputClass = 'mt-2 h-12 w-full rounded-lg border border-black/15 bg-white px-4 text-sm outline-none focus:border-sage'
export const buttonClass = 'inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-forest px-6 text-sm font-semibold text-white hover:bg-[#172e26] disabled:opacity-50'
