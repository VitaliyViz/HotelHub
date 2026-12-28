import { useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'
import { CalendarDays, ChevronLeft, ChevronRight, X } from 'lucide-react'
import { addDays, emptyStay, isDate, kyivToday, mondayIndex, monthStart, moveDay, nights, selectDay, validStay, type StayDates } from '../stayDates'
import { buttonClass } from './Layout'

const shortDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
const fullDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'full', timeZone: 'UTC' })
const monthTitle = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const weekdays = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']
const iconButton = 'grid size-10 place-items-center rounded-full hover:bg-ivory disabled:cursor-default disabled:opacity-30'
const desktop = window.matchMedia('(min-width: 48rem)')

function nightLabel(stay: StayDates) {
  const count = nights(stay)
  return `${count} ${count === 1 ? 'night' : 'nights'}`
}

type Props = { value: StayDates; onChange: (dates: StayDates) => void; search?: boolean }

export function DateRangePicker({ value, onChange, search = false }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState(emptyStay)
  const today = kyivToday()
  const [month, setMonth] = useState(monthStart(today))
  const [cursor, setCursor] = useState(today)
  const complete = validStay(draft, today)
  const nextMonth = monthStart(month, 1)

  function show() {
    const start = isDate(value.checkIn) && value.checkIn >= today ? value.checkIn : ''
    setDraft(validStay(value, today) ? value : { checkIn: start, checkOut: '' })
    setMonth(monthStart(start || today))
    setCursor(start || today)
    setOpen(true)
    dialog.current?.showModal()
  }

  function commit(dates: StayDates) {
    onChange(dates)
    dialog.current?.close()
  }

  useLayoutEffect(() => {
    if (!open) return
    dialog.current?.querySelector<HTMLButtonElement>(`[data-day="${cursor}"]`)?.focus()
    // Keep the focused day visible when the second month collapses on rotation.
    function resize() {
      if (!desktop.matches) setMonth(monthStart(cursor))
    }
    desktop.addEventListener('change', resize)
    return () => desktop.removeEventListener('change', resize)
  }, [open, cursor, month])

  function handleKey(event: KeyboardEvent<HTMLButtonElement>, day: string) {
    const target = moveDay(day, event.key)
    if (!target || event.altKey || event.metaKey || event.ctrlKey) return
    event.preventDefault()
    if (!isDate(target)) return
    const date = target < today ? today : target
    const lastMonth = desktop.matches ? nextMonth : month
    if (date < month) setMonth(monthStart(date))
    else if (monthStart(date) > lastMonth) setMonth(monthStart(month, 1))
    setCursor(date)
  }

  function changeMonth(offset: number) {
    const first = monthStart(month, offset)
    setMonth(first)
    setCursor(first < today ? today : first)
  }

  function calendar(first: string) {
    const length = new Date(addDays(monthStart(first, 1), -1)).getUTCDate()
    return <section key={first} className={first === month ? '' : 'hidden md:block'}>
      <h3 className="text-center font-display text-xl">{monthTitle.format(new Date(first))}</h3>
      <div className="mt-4 grid grid-cols-7 gap-y-1 text-center text-sm">
        {weekdays.map(label => <span key={label} aria-hidden="true" className="pb-2 text-xs font-semibold text-black/55">{label}</span>)}
        {Array.from({ length }, (_, index) => {
          const day = addDays(first, index)
          const start = day === draft.checkIn
          const end = day === draft.checkOut
          const inside = complete && day > draft.checkIn && day < draft.checkOut
          const band = complete && (start || end || inside)
          const label = fullDate.format(new Date(day)) + (start ? ', check-in' : end ? ', check-out' : inside ? ', in stay' : '')
          return <div key={day} style={index === 0 ? { gridColumnStart: mondayIndex(first) + 1 } : undefined}
            className={band ? `bg-sage/20 ${start ? 'rounded-l-full' : end ? 'rounded-r-full' : ''}` : ''}>
            <button type="button" data-day={day} aria-label={label} aria-pressed={start || end || inside}
              aria-current={day === today ? 'date' : undefined} disabled={day < today} tabIndex={cursor === day ? 0 : -1}
              onKeyDown={event => handleKey(event, day)}
              onClick={() => { setCursor(day); setDraft(selectDay(draft, day, today)) }}
              className={`h-10 w-full rounded-full focus-visible:relative focus-visible:z-10 disabled:cursor-default disabled:text-black/30
                ${start || end ? 'bg-forest font-semibold text-white' : 'enabled:hover:bg-sage/30'}
                ${day === today ? 'font-semibold underline decoration-2 underline-offset-4' : ''}`}>
              {index + 1}
            </button>
          </div>
        })}
      </div>
    </section>
  }

  return <>
    <button type="button" onClick={show} aria-haspopup="dialog" aria-expanded={open}
      className={`grid w-full text-left text-sm sm:grid-cols-2 ${search ? 'sm:col-span-2' : 'mt-5 rounded-lg border border-black/15'}`}>
      {([['Check in', value.checkIn], ['Check out', value.checkOut]] as const).map(([label, day]) =>
        <span key={label} className={`flex min-h-18 items-center gap-3 border-black/10 px-4 first:border-b sm:first:border-b-0 sm:first:border-r ${search ? 'border-b lg:border-r lg:border-b-0' : ''}`}>
          <CalendarDays size={19} className="text-sage" aria-hidden="true"/>
          <span>
            <span className="block text-[10px] font-semibold uppercase tracking-widest text-black/55">
              {label}{label === 'Check out' && validStay(value, today) && ` · ${nightLabel(value)}`}
            </span>
            <span className="mt-1 block">{isDate(day) ? shortDate.format(new Date(day)) : 'Add date'}</span>
          </span>
        </span>)}
    </button>
    <dialog ref={dialog} aria-label="Choose stay dates" onClose={() => setOpen(false)}
      onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close() }}
      className="fixed inset-0 m-auto max-h-[94dvh] w-[min(24rem,94vw)] max-w-none rounded-2xl bg-white p-0 text-charcoal shadow-2xl backdrop:bg-forest/45 md:w-[46rem]">
      {open && <div className="p-4 sm:p-6">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-2xl text-forest">Choose stay dates</h2>
          <button type="button" className={iconButton} aria-label="Close calendar" onClick={() => dialog.current?.close()}><X size={20}/></button>
        </div>
        <p role="status" className="mt-1 text-sm text-forest">
          {draft.checkIn ? shortDate.format(new Date(draft.checkIn)) : 'Select check-in'}
          {' – '}{complete ? `${shortDate.format(new Date(draft.checkOut))} · ${nightLabel(draft)}` : 'Select check-out'}
        </p>
        <div className="relative my-6">
          <button type="button" className={`${iconButton} absolute -top-1.5 left-0`} aria-label="Previous month"
            disabled={month <= monthStart(today)} onClick={() => changeMonth(-1)}><ChevronLeft size={18}/></button>
          <button type="button" className={`${iconButton} absolute -top-1.5 right-0`} aria-label="Next month"
            disabled={!isDate(nextMonth)} onClick={() => changeMonth(1)}><ChevronRight size={18}/></button>
          <div className="grid gap-8 md:grid-cols-2">
            {calendar(month)}
            {isDate(nextMonth) && calendar(nextMonth)}
          </div>
        </div>
        <div className="flex items-center justify-between border-t border-black/10 pt-4">
          <button type="button" className="p-2 text-sm font-semibold text-forest underline" onClick={() => commit(emptyStay)}>Clear</button>
          <button type="button" className={buttonClass} disabled={!complete} onClick={() => commit(draft)}>Apply</button>
        </div>
      </div>}
    </dialog>
  </>
}
