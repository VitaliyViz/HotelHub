export type User = { id: string; name: string; email: string; role: 'Customer' | 'Administrator' }
export type Category = { id: string; name: string; description: string; base_nightly_rate: string }
export type Amenity = { id: string; name: string }
export type Service = { id: string; type: string; description: string; unit_price: string; is_active: boolean }
export type Room = { id: string; number: string; category: Category; capacity: number; description: string; photo_references: string[]; amenities: Amenity[]; is_active: boolean }
export type Page<T> = { items: T[]; page: number; page_size: number; total: number }
export type Notification = { id: string; event_id: string; message: string; created_at: string; read_at: string | null }
export type LoyaltyTransaction = { id: string; booking_id: string; points: number; created_at: string }
export type BookingInput = { room_id: string; check_in: string; check_out: string; services: { service_id: string; quantity: number }[] }
export type Quote = { room_id: string; check_in: string; check_out: string; pricing_strategy: string; nightly_rates: { date: string; rate: string }[]; services: { service_id: string; type: string; description: string; quantity: number; unit_price: string; line_total: string }[]; room_subtotal: string; total: string; currency: string }
export type Booking = Omit<Quote, 'room_id'> & { id: string; room_id: string; customer_id: string; category_id: string; status: 'Pending' | 'Confirmed' | 'CheckedIn' | 'Completed' | 'Cancelled'; created_at: string; updated_at: string; confirmed_at: string | null; checked_in_at: string | null; completed_at: string | null; cancelled_at: string | null }

export const apiBase = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '')
export class ApiError extends Error { constructor(message: string, public status: number) { super(message) } }
export async function api<T>(path: string, options: RequestInit = {}, token?: string, expectedStatus?: number): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${apiBase}${path}`, { ...options, headers })
  if (!response.ok) {
    const data = await response.json().catch(() => null) as { error?: { message?: string; details?: { message: string }[] } } | null
    const message = data?.error?.details?.map(detail => detail.message).join('; ') || data?.error?.message || 'Request failed'
    throw new ApiError(message, response.status)
  }
  if (expectedStatus !== undefined && response.status !== expectedStatus) throw new ApiError('Unexpected response from server', response.status)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
export async function allItems<T>(path: string): Promise<T[]> {
  const first = await api<Page<T>>(`${path}?page=1&page_size=100`)
  const pages = await Promise.all(Array.from({ length: Math.ceil(first.total / 100) - 1 }, (_, i) => api<Page<T>>(`${path}?page=${i + 2}&page_size=100`)))
  return [ ...first.items, ...pages.flatMap(page => page.items) ]
}


export type OccupancyReport = { start: string; end: string; occupied_room_nights: number; available_room_nights: number; occupancy_percent: string | null }
export type RevenueReport = { start: string; end: string; currency: 'UAAH'; months: { month: string; revenue: string }[] }
export type CategoryPopularityReport = { start: string; end: string; items: { category_id: string; category_name: string; completed_bookings: number }[] }
export type ReturningCustomersReport = { start: string; end: string; count: number; customers: { customer_id: string; name: string; completed_bookings: number }[] }
