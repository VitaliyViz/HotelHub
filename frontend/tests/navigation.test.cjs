const assert = require('node:assert/strict')
const test = require('node:test')
const fs = require('node:fs')
const path = require('node:path')
const Module = require('node:module')
const ts = require('typescript')

const sourcePath = path.resolve(__dirname, '../src/navigation.ts')
const source = fs.readFileSync(sourcePath, 'utf8')
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
const loaded = new Module(sourcePath, module)
loaded.filename = sourcePath
loaded.paths = Module._nodeModulePaths(path.dirname(sourcePath))
loaded._compile(compiled, sourcePath)
const { handleAreaLink, navigate } = loaded.exports

class Element {
  closest() { return this }
}
class Anchor extends Element {
  constructor(href, { target = '', download = false, external = false } = {}) {
    super()
    this.href = href
    this.target = target
    this.download = download
    this.relList = { contains: value => value === 'external' && external }
  }
  hasAttribute(name) { return name === 'download' && this.download }
}
global.Element = Element
global.HTMLAnchorElement = Anchor

function environment() {
  const window = new EventTarget()
  let url = new URL('https://example.test/admin')
  const stack = [url.href]
  window.location = { get href() { return url.href }, get origin() { return url.origin }, get pathname() { return url.pathname }, get search() { return url.search }, get hash() { return url.hash } }
  window.history = {
    pushState(_state, _title, value) { url = new URL(value, url); stack.push(url.href) },
    replaceState(_state, _title, value) { url = new URL(value, url); stack[stack.length - 1] = url.href },
  }
  global.window = window
  return { window, stack }
}
function click(link, extra = {}) {
  return { target: link, button: 0, defaultPrevented: false, metaKey: false, ctrlKey: false, shiftKey: false, altKey: false, preventDefault() { this.defaultPrevented = true }, ...extra }
}

test('internal links preserve query and notify without a document navigation', () => {
  const { window, stack } = environment()
  let updates = 0
  window.addEventListener('hotelhub:navigation', () => updates++)
  const event = click(new Anchor('https://example.test/admin/bookings?booking=abc&filter=pending'))
  assert.equal(handleAreaLink(event, '/admin'), true)
  assert.equal(event.defaultPrevented, true)
  assert.equal(window.location.search, '?booking=abc&filter=pending')
  assert.equal(stack.length, 2)
  assert.equal(updates, 1)
  navigate('/admin/bookings?filter=pending', true)
  assert.equal(stack.length, 2)
  assert.equal(window.location.search, '?filter=pending')
  assert.equal(updates, 2)
})

test('modified, external, download and new-tab links retain browser behavior', () => {
  environment()
  const events = [
    click(new Anchor('https://example.test/admin/rooms'), { ctrlKey: true }),
    click(new Anchor('https://example.test/admin/rooms'), { metaKey: true }),
    click(new Anchor('https://example.test/admin/rooms'), { button: 1 }),
    click(new Anchor('https://example.test/admin/rooms', { target: '_blank' })),
    click(new Anchor('https://example.test/admin/rooms', { download: true })),
    click(new Anchor('https://other.test/admin/rooms')),
    click(new Anchor('https://example.test/account')),
  ]
  for (const event of events) {
    assert.equal(handleAreaLink(event, '/admin'), false)
    assert.equal(event.defaultPrevented, false)
  }
})

test('customer account links use the same navigation behavior', () => {
  const { window } = environment()
  const event = click(new Anchor('https://example.test/account/bookings/123'))
  assert.equal(handleAreaLink(event, '/account'), true)
  assert.equal(window.location.pathname, '/account/bookings/123')
})

test('administrator can switch between the website and dashboard using history', () => {
  const { window, stack } = environment()
  const home = click(new Anchor('/'))
  assert.equal(handleAreaLink(home, '/'), true)
  assert.equal(home.defaultPrevented, true)
  assert.equal(window.location.pathname, '/')
  assert.equal(handleAreaLink(click(new Anchor('/rooms')), '/'), false)
  assert.equal(handleAreaLink(click(new Anchor('/#services')), '/'), false)
  assert.equal(handleAreaLink(click(new Anchor('/admin')), '/admin'), true)
  assert.equal(window.location.pathname, '/admin')
  assert.equal(stack.length, 3)
})
