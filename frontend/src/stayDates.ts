export type StayDates = { checkIn: string; checkOut: string }
export const emptyStay: StayDates = { checkIn: '', checkOut: '' }

const kyivCalendar = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Europe/Kyiv', year: 'numeric', month: '2-digit', day: '2-digit',
})

export function kyivToday(now = new Date()) {
  const parts = Object.fromEntries(kyivCalendar.formatToParts(now).map(part => [part.type, part.value]))
  return `${parts.year}-${parts.month}-${parts.day}`
}

// Keep calendar arithmetic at UTC midnight, independent of DST and the browser's zone.
function iso(date: Date) {
  return date.toISOString().split('T')[0]
}

export function isDate(day: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || day.startsWith('0000')) return false
  const date = new Date(day)
  return Number.isFinite(date.getTime()) && iso(date) === day
}

export function validStay({ checkIn, checkOut }: StayDates, today = kyivToday()) {
  return isDate(checkIn) && isDate(checkOut) && checkIn >= today && checkOut > checkIn
}

export function nights({ checkIn, checkOut }: StayDates) {
  return (Date.parse(checkOut) - Date.parse(checkIn)) / 86_400_000
}

export function selectDay(stay: StayDates, day: string, today: string): StayDates {
  if (!isDate(day) || day < today) return stay
  if (!stay.checkIn || stay.checkOut || day <= stay.checkIn) return { checkIn: day, checkOut: '' }
  return { ...stay, checkOut: day }
}

export function addDays(day: string, count: number) {
  const date = new Date(day)
  date.setUTCDate(date.getUTCDate() + count)
  return iso(date)
}

export function monthStart(day: string, offset = 0) {
  const date = new Date(day)
  date.setUTCMonth(date.getUTCMonth() + offset, 1)
  return iso(date)
}

export function mondayIndex(day: string) {
  return (new Date(day).getUTCDay() + 6) % 7
}

export function moveDay(day: string, key: string) {
  switch (key) {
    case 'ArrowLeft': return addDays(day, -1)
    case 'ArrowRight': return addDays(day, 1)
    case 'ArrowUp': return addDays(day, -7)
    case 'ArrowDown': return addDays(day, 7)
    case 'Home': return addDays(day, -mondayIndex(day))
    case 'End': return addDays(day, 6 - mondayIndex(day))
    case 'PageUp':
    case 'PageDown': {
      const first = monthStart(day, key === 'PageUp' ? -1 : 1)
      const last = addDays(monthStart(first, 1), -1)
      const candidate = first.slice(0, 8) + day.slice(-2)
      return candidate > last ? last : candidate
    }
    default: return null
  }
}
