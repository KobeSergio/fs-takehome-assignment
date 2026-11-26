import { useCallback, useEffect, useState } from 'react'
import { parseState, serializeState, type UrlState } from './urlState'

const FILTER_KEYS: (keyof UrlState)[] = ['q', 'category', 'sort', 'pageSize']

/** URL query string as React state. Back/forward and reload restore it. */
export function useUrlState(): [UrlState, (patch: Partial<UrlState>) => void] {
  const [state, setState] = useState<UrlState>(() => parseState(window.location.search))

  useEffect(() => {
    const onPop = () => setState(parseState(window.location.search))
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  const update = useCallback((patch: Partial<UrlState>) => {
    const prev = parseState(window.location.search)
    const next = { ...prev, ...patch }
    // Changing any filter resets pagination unless page was set explicitly.
    if (!('page' in patch) && FILTER_KEYS.some((k) => k in patch && patch[k] !== prev[k])) {
      next.page = 1
    }
    const search = serializeState(next)
    if (search !== window.location.search) {
      window.history.pushState(null, '', `${window.location.pathname}${search}`)
    }
    setState(next)
  }, [])

  return [state, update]
}
