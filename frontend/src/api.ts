export const API_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000'

export type Sort = 'price_asc' | 'price_desc'

export interface CategoryRef {
  id: number
  name: string
  slug: string
}

export interface ProductItem {
  id: number
  name: string
  generic_name: string | null
  category: CategoryRef
  manufacturer: { id: number; name: string } | null
  requires_prescription: boolean
  image_url: string | null
  base_price: string
  cheapest_variant: {
    id: number
    sku: string
    label: string
    effective_price: string
  }
}

export interface SearchResponse {
  items: ProductItem[]
  page: number
  page_size: number
  total: number
  total_pages: number
}

export interface CategoriesResponse {
  items: CategoryRef[]
}

export interface BestsellerProduct {
  rank: number
  product_id: number
  product_name: string
  units_sold: number
}

export interface BestsellerCategory {
  category_id: number
  category_name: string
  category_slug: string
  products: BestsellerProduct[]
}

export interface BestsellersResponse {
  window_days: number
  limit: number
  categories: BestsellerCategory[]
}

export interface SearchParams {
  q: string
  category: string
  sort: Sort
  page: number
  pageSize: number
}

export function buildSearchQuery(p: SearchParams): string {
  const qs = new URLSearchParams()
  const q = p.q.trim()
  if (q) qs.set('q', q)
  if (p.category) qs.set('category', p.category)
  qs.set('sort', p.sort)
  qs.set('page', String(p.page))
  qs.set('page_size', String(p.pageSize))
  return qs.toString()
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { signal })
  if (!res.ok) {
    throw new Error(`Request failed (${res.status} ${res.statusText})`)
  }
  return (await res.json()) as T
}

export function searchProducts(p: SearchParams, signal?: AbortSignal) {
  return getJson<SearchResponse>(`/api/products/search?${buildSearchQuery(p)}`, signal)
}

export function fetchCategories(signal?: AbortSignal) {
  return getJson<CategoriesResponse>('/api/categories', signal)
}

export function fetchBestsellers(days: number, signal?: AbortSignal) {
  return getJson<BestsellersResponse>(`/api/analytics/bestsellers?days=${days}`, signal)
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatProduct {
  id: number
  name: string
  generic_name: string
  category: string
  requires_prescription: boolean
  in_stock_units: number
  cheapest_price: string
}

export interface ChatResponse {
  reply: string
  products: ChatProduct[]
  mode: 'llm' | 'retrieval_only'
}

export async function sendChat(messages: ChatMessage[], signal?: AbortSignal): Promise<ChatResponse> {
  const res = await fetch(`${API_URL}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages }),
    signal,
  })
  if (!res.ok) {
    throw new Error(`Request failed (${res.status} ${res.statusText})`)
  }
  return (await res.json()) as ChatResponse
}
