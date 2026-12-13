import { AuthProvider } from './auth'
import { AdminArea } from './pages/AdminArea'
import { Shell } from './components/Layout'
import { AuthPage } from './pages/AuthPage'
import { Home, RoomDetail, Rooms } from './pages/Catalog'
import { BookingPage } from './pages/BookingPage'
import { Account } from './pages/Account'
import { useLocation } from './navigation'

function Routes() {
  const url = useLocation()
  const location = new URL(url, window.location.origin)
  const path = location.pathname.replace(/\/$/, '') || '/'
  if (path === '/') return <Home/>
  if (path === '/rooms') return <Rooms/>
  if (path.startsWith('/rooms/')) return <RoomDetail id={path.slice('/rooms/'.length)}/>
  if (path.startsWith('/booking/')) return <BookingPage id={path.slice('/booking/'.length)}/>
  if (path === '/signin') return <AuthPage signup={false}/>
  if (path === '/signup') return <AuthPage signup/>
  if (path === '/account' || path.startsWith('/account/')) return <Account path={path}/>
  if (path === '/admin' || path.startsWith('/admin/')) return <AdminArea path={path} search={location.search}/>
  return <Shell><main className="mx-auto min-h-[60vh] max-w-7xl px-6 py-16"><h1 className="font-display text-4xl">Page not found</h1><a href="/" className="mt-4 inline-block underline">Return home</a></main></Shell>
}
export default function App() { return <AuthProvider><Routes/></AuthProvider> }

