import type { Sort } from './api'

export type View = 'products' | 'bestsellers' | 'chat'

export const PAGE_SIZES = [10, 20, 50] as const
export const DAYS_OPTIONS = [7, 30, 90] as const

export interface UrlState {
  view: View
  q: string
  category: string
  sort: Sort
  page: number
  pageSize: number
  days: number
}

export const DEFAULT_STATE: UrlState = {
  view: 'products',
  q: '',
  category: '',
  sort: 'price_asc',
  page: 1,
  pageSize: 20,
  days: 30,
}

function intIn(raw: string | null, allowed: readonly number[], fallback: number): number {
  const n = Number(raw)
  return allowed.includes(n) ? n : fallback
}

export function parseState(search: string): UrlState {
  const p = new URLSearchParams(search)
  const page = Number.parseInt(p.get('page') ?? '', 10)
  return {
    view: p.get('view') === 'bestsellers' ? 'bestsellers' : p.get('view') === 'chat' ? 'chat' : 'products',
    q: p.get('q') ?? '',
    category: p.get('category') ?? '',
    sort: p.get('sort') === 'price_desc' ? 'price_desc' : 'price_asc',
    page: Number.isFinite(page) && page >= 1 ? page : 1,
    pageSize: intIn(p.get('page_size'), PAGE_SIZES, DEFAULT_STATE.pageSize),
    days: intIn(p.get('days'), DAYS_OPTIONS, DEFAULT_STATE.days),
  }
}

/** Serialize only values that differ from the defaults. */
export function serializeState(s: UrlState): string {
  const p = new URLSearchParams()
  if (s.view !== DEFAULT_STATE.view) p.set('view', s.view)
  if (s.q) p.set('q', s.q)
  if (s.category) p.set('category', s.category)
  if (s.sort !== DEFAULT_STATE.sort) p.set('sort', s.sort)
  if (s.page !== 1) p.set('page', String(s.page))
  if (s.pageSize !== DEFAULT_STATE.pageSize) p.set('page_size', String(s.pageSize))
  if (s.days !== DEFAULT_STATE.days) p.set('days', String(s.days))
  const out = p.toString()
  return out ? `?${out}` : ''
}
