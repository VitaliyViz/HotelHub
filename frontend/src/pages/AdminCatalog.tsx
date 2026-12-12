import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { ConciergeBell, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { api, ApiError, type Amenity, type Category, type Page, type Room, type Service } from '../api'
import { Modal, useAdminApi } from './AdminShared'
import { RoomImage } from '../components/RoomCard'

type Section = 'Rooms' | 'Categories' | 'Services'
type Item = Room | Category | Service
type Form = { number: string; category_id: string; capacity: string; description: string; photos: string; amenity_ids: string[]; is_active: boolean; name: string; rate: string; type: string }
type Dialog = { mode: 'new' | 'details' | 'edit' | 'delete' | 'toggle'; item?: Item }
const primary = 'inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-forest px-4 text-sm font-semibold text-white hover:bg-[#172e26] disabled:cursor-not-allowed disabled:opacity-50'
const outline = 'inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-black/10 bg-white px-4 text-sm font-semibold text-forest hover:bg-ivory disabled:opacity-50'
const input = 'mt-2 w-full rounded-lg border border-black/10 bg-white px-3 py-2.5 text-sm outline-none focus:border-sage'
const empty: Form = { number: '', category_id: '', capacity: '2', description: '', photos: '', amenity_ids: [], is_active: true, name: '', rate: '', type: 'meals' }
const paths: Record<Section, string> = { Rooms: '/rooms', Categories: '/room-categories', Services: '/services' }
const singular: Record<Section, string> = { Rooms: 'room', Categories: 'category', Services: 'service' }
const title: Record<Section, string> = { Rooms: 'Room inventory', Categories: 'Room categories', Services: 'Guest services' }
function status(active: boolean) { return <span className={`inline-flex rounded-full px-3 py-1 text-[11px] font-semibold ${active ? 'bg-emerald-100 text-emerald-900' : 'bg-slate-200 text-slate-800'}`}>{active ? 'Active' : 'Inactive'}</span> }
function label(section: Section, item: Item) { return section === 'Rooms' ? `Room ${(item as Room).number}` : section === 'Categories' ? (item as Category).name : (item as Service).type }
function errorText(e: unknown) {
  if (!(e instanceof ApiError)) return 'Unable to connect to the server.'
  if (e.status === 401) return 'Your session has expired. Please sign in again.'
  if (e.status === 403) return 'Access denied. Administrator permission is required.'
  return e.message
}
function toForm(section: Section, item: Item): Form {
  if (section === 'Rooms') { const r = item as Room; return { ...empty, number: r.number, category_id: r.category.id, capacity: String(r.capacity), description: r.description, photos: r.photo_references.join('\n'), amenity_ids: r.amenities.map(a => a.id), is_active: r.is_active } }
  if (section === 'Categories') { const c = item as Category; return { ...empty, name: c.name, description: c.description, rate: c.base_nightly_rate } }
  const s = item as Service; return { ...empty, type: s.type, description: s.description, rate: s.unit_price, is_active: s.is_active }
}
function validate(section: Section, form: Form): string {
  if (!form.description.trim()) return 'Description is required.'
  if (section === 'Rooms') {
    if (!form.number.trim() || form.number.length > 30) return 'Room number is required and must be at most 30 characters.'
    if (!form.category_id) return 'Select a category.'
    if (!/^\d+$/.test(form.capacity) || Number(form.capacity) < 1 || Number(form.capacity) > 2147483647) return 'Capacity must be a positive integer no greater than 2147483647.'
    if (form.photos.split('\n').some(line => line.length > 0 && !line.trim())) return 'Photo references cannot contain blank entries.'
  } else {
    if (section === 'Categories' && (!form.name.trim() || form.name.length > 40)) return 'Category name is required and must be at most 40 characters.'
    if (!/^\d{1,10}(\.\d{1,2})?$/.test(form.rate) || Number(form.rate) >= 10000000000) return 'Enter a nonnegative amount below 10000000000 with at most two decimal places.'
    if (section === 'Services' && !['meals', 'transfer', 'spa'].includes(form.type)) return 'Select a valid service type.'
  }
  return ''
}
function payload(section: Section, f: Form) {
  if (section === 'Rooms') return { number: f.number.trim(), category_id: f.category_id, capacity: Number(f.capacity), description: f.description.trim(), photo_references: f.photos.split('\n').map(x => x.trim()).filter(Boolean), amenity_ids: f.amenity_ids, is_active: f.is_active }
  if (section === 'Categories') return { name: f.name.trim(), description: f.description.trim(), base_nightly_rate: f.rate }
  return { type: f.type, description: f.description.trim(), unit_price: f.rate, is_active: f.is_active }
}
async function allPages<T>(load: (path: string) => Promise<Page<T>>, path: string): Promise<T[]> {
  const first = await load(`${path}?page=1&page_size=100`)
  const rest = await Promise.all(Array.from({ length: Math.max(0, Math.ceil(first.total / 100) - 1) }, (_, i) => load(`${path}?page=${i + 2}&page_size=100`)))
  return [...first.items, ...rest.flatMap(p => p.items)]
}
export function CatalogManagement({ section }: { section: Section }) {
  const request = useAdminApi(), path = paths[section], noun = singular[section]
  const [page, setPage] = useState(1), [filter, setFilter] = useState(''), [revision, refresh] = useState(0)
  const [data, setData] = useState<Page<Item> | null>(null), [loading, setLoading] = useState(true), [listError, setListError] = useState('')
  const [dialog, setDialog] = useState<Dialog | null>(null), [form, setForm] = useState<Form>(empty)
  const [categories, setCategories] = useState<Category[]>([]), [amenities, setAmenities] = useState<Amenity[]>([])
  const [dialogReady, setDialogReady] = useState(false), [dialogLoading, setDialogLoading] = useState(false), [dialogError, setDialogError] = useState(''), [pending, setPending] = useState(false), [uncertain, setUncertain] = useState(false)
  const sequence = useRef(0), submitting = useRef(false)
  useEffect(() => {
    let active = true; setLoading(true); setListError('')
    const params = new URLSearchParams({ page: String(page), page_size: '20' }); if (filter) params.set('is_active', filter)
    request<Page<Item>>(`${path}?${params}`).then(result => { if (active) { if (!result.items.length && result.total && page > 1) setPage(Math.max(1, Math.ceil(result.total / result.page_size))); else setData(result) } }).catch(e => { if (active) { setData(null); setListError(errorText(e)) } }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [request, path, page, filter, revision])
  async function open(mode: Dialog['mode'], item?: Item) {
    const current = ++sequence.current; setDialog({ mode, item }); setDialogError(''); setUncertain(false); setDialogReady(false); setDialogLoading(true)
    try {
      const [fresh, options] = await Promise.all([
        item ? request<Item>(`${path}/${encodeURIComponent(item.id)}`) : Promise.resolve(undefined),
        section === 'Rooms' && (mode === 'new' || mode === 'edit') ? Promise.all([allPages(p => request<Page<Category>>(p), '/room-categories'), allPages(p => api<Page<Amenity>>(p), '/amenities')]) : Promise.resolve(undefined),
      ])
      if (current !== sequence.current) return
      if (fresh) setDialog({ mode, item: fresh })
      if (options) { setCategories(options[0]); setAmenities(options[1]) }
      setForm(fresh ? toForm(section, fresh) : { ...empty }); setDialogReady(true)
    } catch (e) { if (current === sequence.current) setDialogError(errorText(e)) } finally { if (current === sequence.current) setDialogLoading(false) }
  }
  const close = useCallback(() => { if (submitting.current) return; sequence.current++; setDialog(null); setDialogError(''); setUncertain(false) }, [])
  async function mutate(e?: FormEvent) {
    e?.preventDefault(); if (!dialog || submitting.current || uncertain || dialogLoading || !dialogReady) return
    if (dialog.mode === 'new' || dialog.mode === 'edit') { const error = validate(section, form); if (error) { setDialogError(error); return } }
    const method = dialog.mode === 'new' ? 'POST' : dialog.mode === 'delete' ? 'DELETE' : 'PATCH'
    const url = dialog.item ? `${path}/${encodeURIComponent(dialog.item.id)}` : path
    const body = dialog.mode === 'toggle' && dialog.item ? { is_active: !(dialog.item as Room | Service).is_active } : payload(section, form)
    submitting.current = true; setPending(true); setDialogError('')
    try {
      await request<Item | void>(url, { method, ...(method === 'DELETE' ? {} : { body: JSON.stringify(body) }) })
      setDialog(null); refresh(n => n + 1)
    } catch (err) {
      if (!(err instanceof ApiError) || err.status >= 500) { setUncertain(true); setDialogError('The server response was lost or failed. The change may have been applied. Close this dialog and refresh the inventory before trying again.'); refresh(n => n + 1) }
      else { setDialogError(errorText(err)); if (err.status === 404 || err.status === 409) refresh(n => n + 1) }
    } finally { submitting.current = false; setPending(false) }
  }
  const option = categories.find(c => c.id === form.category_id)
  return <>
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div><h1 className="font-display text-3xl">{title[section]}</h1><p className="mt-1 text-sm text-black/50">{section === 'Rooms' ? 'Manage room details and availability.' : section === 'Categories' ? 'Define guest-facing categories and starting rates.' : 'Manage meals, transfers and spa services.'}</p></div><div className="flex gap-2"><button className={outline} disabled={loading} onClick={() => refresh(n => n + 1)}><RefreshCw size={16}/> Refresh</button><button className={primary} onClick={() => open('new')}><Plus size={16}/> Add {noun}</button></div></div>
    {section !== 'Categories' && <label className="mb-5 block max-w-xs text-xs font-semibold text-black/60">Status<select className={input} value={filter} onChange={e => { setPage(1); setFilter(e.target.value) }}><option value="">All statuses</option><option value="true">Active</option><option value="false">Inactive</option></select></label>}
    {listError && <p role="alert" className="mb-5 rounded-lg bg-red-50 p-4 text-sm text-red-800">{listError}</p>}
    {loading ? <p role="status" className="rounded-xl bg-white p-6">Loading {section.toLowerCase()}…</p> : data && !data.items.length ? <p className="rounded-xl bg-white p-6">No {section.toLowerCase()} found.</p> : data && <div className={section === 'Categories' ? 'grid gap-4 lg:grid-cols-3' : 'grid gap-4'}>{data.items.map(item => {
      const r = item as Room, c = item as Category, s = item as Service
      return <article key={item.id} className={section === 'Categories' ? 'flex flex-col rounded-xl bg-white p-6' : 'rounded-xl bg-white p-5 sm:flex sm:items-center sm:gap-5'}>
        {section === 'Rooms' && <RoomImage room={r} className="h-32 w-full shrink-0 rounded-lg sm:h-24 sm:w-32"/>}{section === 'Services' && <span className="mb-3 grid size-12 shrink-0 place-items-center rounded-full bg-ivory text-forest sm:mb-0"><ConciergeBell size={20}/></span>}
        <div className="min-w-0 flex-1">{section === 'Categories' ? <><p className="text-xs font-semibold uppercase tracking-widest text-sage">From {c.base_nightly_rate} UAH</p><h2 className="mt-2 font-display text-2xl">{c.name}</h2><p className="mt-3 text-sm leading-6 text-black/60">{c.description}</p></> : <><div className="flex flex-wrap items-center gap-2"><h2 className="font-semibold">{label(section, item)}</h2>{status(section === 'Rooms' ? r.is_active : s.is_active)}</div><p className="mt-1 text-sm text-black/60">{section === 'Rooms' ? `${r.category.name} · Up to ${r.capacity} guests` : s.description}</p>{section === 'Rooms' && <p className="mt-2 text-xs text-black/55">{r.amenities.map(a => a.name).join(' · ') || 'No amenities'}</p>}</>}</div>
        {section !== 'Categories' && <p className="mt-3 font-semibold text-forest sm:mt-0">{section === 'Rooms' ? r.category.base_nightly_rate : s.unit_price} UAH <span className="block text-[10px] font-normal text-black/50">{section === 'Rooms' ? 'category base rate per night' : 'per unit'}</span></p>}
        <div className={`mt-4 flex flex-wrap gap-2 ${section === 'Categories' ? 'border-t border-black/5 pt-4' : 'sm:mt-0'}`}><button className={outline} onClick={() => open('details', item)}>Details</button>{section !== 'Categories' && <button className={outline} onClick={() => open('toggle', item)}>{(item as Room | Service).is_active ? 'Deactivate' : 'Activate'}</button>}<button className="grid size-10 place-items-center rounded-lg bg-ivory" aria-label={`Edit ${label(section, item)}`} onClick={() => open('edit', item)}><Pencil size={15}/></button><button className="grid size-10 place-items-center rounded-lg bg-red-50 text-red-700" aria-label={`Delete ${label(section, item)}`} onClick={() => open('delete', item)}><Trash2 size={15}/></button></div>
      </article>
    })}</div>}
    {data && <div className="mt-5 flex flex-wrap items-center justify-between gap-3 text-sm"><span>Page {data.page} · {data.total} {section.toLowerCase()}</span><div className="flex gap-2"><button className={outline} disabled={loading || page <= 1} onClick={() => setPage(n => n - 1)}>Previous</button><button className={outline} disabled={loading || page * data.page_size >= data.total} onClick={() => setPage(n => n + 1)}>Next</button></div></div>}
    {dialog && <Modal title={`${dialog.mode === 'new' ? 'Add' : dialog.mode === 'details' ? 'Details' : dialog.mode === 'edit' ? 'Edit' : dialog.mode === 'delete' ? 'Delete' : (dialog.item as Room | Service | undefined)?.is_active ? 'Deactivate' : 'Activate'} ${noun}`} close={close}>
      {dialogLoading ? <p role="status" className="mt-6">Loading…</p> : <>{dialogError && <p role="alert" className="mt-5 rounded-lg bg-red-50 p-3 text-sm text-red-800">{dialogError}</p>}
      {dialog.mode === 'details' && dialog.item && dialogReady && !dialogError && <div className="mt-6 space-y-3 break-words text-sm"><p><strong>UUID:</strong> {dialog.item.id}</p>{section === 'Rooms' ? <><p><strong>Number:</strong> {(dialog.item as Room).number}</p><p><strong>Category:</strong> {(dialog.item as Room).category.name} ({(dialog.item as Room).category.id})</p><p><strong>Category base rate:</strong> {(dialog.item as Room).category.base_nightly_rate} UAH / night</p><p><strong>Capacity:</strong> {(dialog.item as Room).capacity}</p><p><strong>Amenities:</strong> {(dialog.item as Room).amenities.map(a => `${a.name} (${a.id})`).join(', ') || 'None'}</p><p><strong>Photo references:</strong> {(dialog.item as Room).photo_references.join(', ') || 'None'}</p></> : section === 'Categories' ? <><p><strong>Name:</strong> {(dialog.item as Category).name}</p><p><strong>Base nightly rate:</strong> {(dialog.item as Category).base_nightly_rate} UAH</p></> : <><p><strong>Type:</strong> {(dialog.item as Service).type}</p><p><strong>Unit price:</strong> {(dialog.item as Service).unit_price} UAH</p></>}<p><strong>Description:</strong> {dialog.item.description}</p>{section !== 'Categories' && status((dialog.item as Room | Service).is_active)}</div>}
      {(dialog.mode === 'new' || dialog.mode === 'edit') && !uncertain && dialogReady && <form onSubmit={mutate} className="mt-6 space-y-4">
        {section === 'Rooms' && <><div className="grid gap-4 sm:grid-cols-2"><label className="text-xs font-semibold text-black/60">Room number *<input className={input} required maxLength={30} value={form.number} onChange={e => setForm({ ...form, number: e.target.value })}/></label><label className="text-xs font-semibold text-black/60">Category *<select className={input} required value={form.category_id} onChange={e => setForm({ ...form, category_id: e.target.value })}><option value="">Select category</option>{categories.map(c => <option key={c.id} value={c.id}>{c.name} ({c.id})</option>)}</select></label><label className="text-xs font-semibold text-black/60">Capacity *<input className={input} type="number" required min="1" max="2147483647" step="1" value={form.capacity} onChange={e => setForm({ ...form, capacity: e.target.value })}/></label><p className="self-end pb-3 text-sm">Category base rate: {option ? `${option.base_nightly_rate} UAH / night` : '—'}</p></div><label className="block text-xs font-semibold text-black/60">Photo references (one per line)<textarea className={input} rows={3} value={form.photos} onChange={e => setForm({ ...form, photos: e.target.value })}/></label><fieldset><legend className="text-xs font-semibold text-black/60">Amenities</legend><div className="mt-2 grid gap-2 sm:grid-cols-2">{amenities.length ? amenities.map(a => <label key={a.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.amenity_ids.includes(a.id)} onChange={e => setForm({ ...form, amenity_ids: e.target.checked ? [...form.amenity_ids, a.id] : form.amenity_ids.filter(id => id !== a.id) })}/>{a.name}</label>) : <span className="text-sm text-black/50">No amenities available.</span>}</div></fieldset></>}
        {section === 'Categories' && <label className="block text-xs font-semibold text-black/60">Category name *<input className={input} required maxLength={40} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })}/></label>}
        {section === 'Services' && <label className="block text-xs font-semibold text-black/60">Service type *<select className={input} value={form.type} onChange={e => setForm({ ...form, type: e.target.value })}><option value="meals">Meals</option><option value="transfer">Transfer</option><option value="spa">Spa</option></select></label>}
        <label className="block text-xs font-semibold text-black/60">Description *<textarea className={input} rows={3} required value={form.description} onChange={e => setForm({ ...form, description: e.target.value })}/></label>
        {section !== 'Rooms' && <label className="block text-xs font-semibold text-black/60">{section === 'Categories' ? 'Base nightly rate' : 'Unit price'} (UAH) *<input className={input} required inputMode="decimal" value={form.rate} onChange={e => setForm({ ...form, rate: e.target.value })}/></label>}
        {section !== 'Categories' && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.is_active} onChange={e => setForm({ ...form, is_active: e.target.checked })}/> Active</label>}
        <div className="flex justify-end gap-3 pt-3"><button type="button" className={outline} onClick={close} disabled={pending}>Cancel</button><button className={primary} disabled={pending}>{pending ? 'Saving…' : `Save ${noun}`}</button></div>
      </form>}
      {(dialog.mode === 'delete' || dialog.mode === 'toggle') && dialog.item && dialogReady && <><p className="mt-5 text-sm leading-6 text-black/60">{dialog.mode === 'delete' ? `Delete ${label(section, dialog.item)}? This action cannot be undone.` : `${(dialog.item as Room | Service).is_active ? 'Deactivate' : 'Activate'} ${label(section, dialog.item)}?`}</p><div className="mt-7 flex justify-end gap-3"><button className={outline} onClick={close} disabled={pending}>Cancel</button><button className={dialog.mode === 'delete' ? `${primary} !bg-red-700` : primary} disabled={pending || uncertain} onClick={() => mutate()}>{pending ? 'Saving…' : dialog.mode === 'delete' ? 'Delete' : (dialog.item as Room | Service).is_active ? 'Deactivate' : 'Activate'}</button></div></>}
      </>}
    </Modal>}
  </>
}
