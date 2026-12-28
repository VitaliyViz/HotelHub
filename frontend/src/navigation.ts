import { useSyncExternalStore, type MouseEvent } from 'react'

const navigationEvent = 'hotelhub:navigation'

function subscribe(callback: () => void) {
  window.addEventListener('popstate', callback)
  window.addEventListener(navigationEvent, callback)
  return () => {
    window.removeEventListener('popstate', callback)
    window.removeEventListener(navigationEvent, callback)
  }
}

function currentLocation() {
  return window.location.pathname + window.location.search + window.location.hash
}

export function useLocation() {
  return useSyncExternalStore(subscribe, currentLocation, () => '/')
}

export function navigate(url: string, replace = false) {
  if (replace) window.history.replaceState(null, '', url)
  else if (url !== currentLocation()) window.history.pushState(null, '', url)
  window.dispatchEvent(new Event(navigationEvent))
}

// The public home link matches only "/", not every path on the site.
export function handleAreaLink(event: MouseEvent<HTMLElement>, area: '/admin' | '/account' | '/') {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return false
  const target = event.target
  if (!(target instanceof Element)) return false
  const link = target.closest('a[href]')
  if (!(link instanceof HTMLAnchorElement) || link.hasAttribute('download') || (link.target && link.target.toLowerCase() !== '_self') || link.relList.contains('external')) return false
  const url = new URL(link.href, window.location.href)
  const matches = url.pathname === area || (area !== '/' && url.pathname.startsWith(`${area}/`))
  if (url.origin !== window.location.origin || !matches || url.hash) return false
  event.preventDefault()
  navigate(url.pathname + url.search + url.hash)
  return true
}
