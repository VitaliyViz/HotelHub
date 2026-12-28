const assert = require('node:assert/strict')
const test = require('node:test')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')

const source = fs.readFileSync(path.join(__dirname, '../src/stayDates.ts'), 'utf8')
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } })
const dates = {}
new Function('exports', compiled.outputText)(dates)
const { addDays, emptyStay, isDate, kyivToday, mondayIndex, monthStart, moveDay, nights, selectDay, validStay } = dates

const today = '2026-12-28'

test('Kyiv midnight determines the earliest arrival, even outside the hotel time zone', () => {
  assert.equal(kyivToday(new Date('2026-12-27T21:59:59Z')), '2026-12-27')
  assert.equal(kyivToday(new Date('2026-12-27T22:00:00Z')), today)
  assert.equal(kyivToday(new Date('2027-07-30T21:00:00Z')), '2027-07-31')
})

test('stays count calendar nights across month, year, leap day and DST boundaries', () => {
  for (const [checkIn, checkOut, expected] of [
    [today, '2026-12-29', 1],
    ['2027-01-29', '2027-02-02', 4],
    ['2026-12-30', '2027-01-06', 7],
    ['2028-02-28', '2028-03-01', 2],
    ['2027-03-27', '2027-03-29', 2],
    ['2027-10-30', '2027-11-01', 2],
  ]) {
    const range = { checkIn, checkOut }
    assert.ok(validStay(range, today))
    assert.equal(nights(range), expected)
    assert.equal(addDays(checkIn, expected), checkOut)
  }
})

test('invalid, incomplete, past, zero-night and reversed dates cannot be applied', () => {
  for (const invalid of ['', '2027-02-29', '2027-04-31', '2027-13-01', '2027-1-01', '2027-01-01T00:00Z']) {
    assert.equal(isDate(invalid), false)
    assert.equal(validStay({ checkIn: invalid, checkOut: '2028-01-01' }, today), false)
    assert.equal(validStay({ checkIn: today, checkOut: invalid }, today), false)
  }
  for (const checkIn of ['2026-12-27', '2026-12-30', '2026-12-31']) {
    assert.equal(validStay({ checkIn, checkOut: '2026-12-30' }, today), false)
  }
})

test('a new selection replaces the range and an earlier click restarts check-in', () => {
  assert.equal(selectDay(emptyStay, '2026-12-27', today), emptyStay)
  const start = selectDay(emptyStay, '2026-12-30', today)
  assert.deepEqual(selectDay(start, start.checkIn, today), start)
  const stay = selectDay(start, '2027-01-06', today)
  assert.equal(nights(stay), 7)
  const changed = selectDay(stay, '2027-01-02', today)
  assert.deepEqual(changed, { checkIn: '2027-01-02', checkOut: '' })
  assert.deepEqual(selectDay(changed, today, today), { checkIn: today, checkOut: '' })
  assert.equal(validStay(emptyStay, today), false)
  assert.equal(nights(stay), 7)
})

test('Monday-first keyboard navigation crosses months and clamps to the last day', () => {
  assert.equal(mondayIndex(today), 0)
  assert.equal(monthStart(today, 1), '2027-01-01')
  assert.equal(moveDay('2027-01-01', 'Home'), today)
  assert.equal(moveDay(today, 'End'), '2027-01-03')
  assert.equal(moveDay('2026-12-31', 'ArrowRight'), '2027-01-01')
  assert.equal(moveDay('2027-01-01', 'ArrowLeft'), '2026-12-31')
  assert.equal(moveDay(today, 'ArrowDown'), '2027-01-04')
  assert.equal(moveDay('2027-01-04', 'ArrowUp'), today)
  assert.equal(moveDay('2028-01-31', 'PageDown'), '2028-02-29')
  assert.equal(moveDay('2027-03-31', 'PageUp'), '2027-02-28')
  assert.equal(moveDay(today, 'Tab'), null)
})
