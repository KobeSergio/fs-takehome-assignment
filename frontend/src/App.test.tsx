import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App'
import { FALLBACK_CATEGORIES } from './categories'

const bestsellers = {
  window_days: 30,
  limit: 10,
  categories: [{ category_id: 1, category_name: 'Analgesics', category_slug: 'analgesics', products: [] }],
}
const categories = {
  items: [
    { id: 1, name: 'Analgesics', slug: 'analgesics' },
    { id: 5, name: 'Vitamins', slug: 'vitamins' },
  ],
}
const search = { items: [], page: 1, page_size: 20, total: 0, total_pages: 0 }

type Route = () => Promise<unknown>
const ok = (body: unknown): Route => async () => ({ ok: true, json: async () => body })
const fail: Route = async () => ({ ok: false, status: 500, statusText: 'Server Error' })

/** Stub fetch per endpoint; anything not overridden gets a successful default response. */
function stubApi(overrides: { categories?: Route; bestsellers?: Route } = {}) {
  const routes = { categories: ok(categories), bestsellers: ok(bestsellers), ...overrides }
  const fetchMock = vi.fn((url: string) => {
    if (url.includes('/api/categories')) return routes.categories()
    if (url.includes('bestsellers')) return routes.bestsellers()
    return ok(search)()
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  )
}

const categorySelect = () => screen.findByRole('combobox', { name: 'Category' })
const optionLabels = (select: HTMLElement) => within(select).getAllByRole('option').map((o) => o.textContent)

beforeEach(() => {
  stubApi()
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

describe('active filter chips', () => {
  it('renders chips from the URL and removes one', async () => {
    window.history.replaceState(null, '', '/?q=aspirin&category=analgesics&sort=price_desc&page=2')
    renderApp()
    expect(screen.getByText('Search: "aspirin"')).toBeInTheDocument()
    expect(await screen.findByText('Category: Analgesics')).toBeInTheDocument()
    expect(screen.getByText('Sort: Price high to low')).toBeInTheDocument()
    expect(screen.getByText('Page size: 20')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /Remove filter Category/ }))
    expect(screen.queryByText('Category: Analgesics')).not.toBeInTheDocument()
    const params = new URLSearchParams(window.location.search)
    expect(params.has('category')).toBe(false)
    expect(params.get('q')).toBe('aspirin')
    expect(params.has('page')).toBe(false) // page reset to 1
  })

  it('clear all resets the URL', async () => {
    window.history.replaceState(null, '', '/?q=aspirin&sort=price_desc&page_size=50')
    renderApp()
    await userEvent.click(screen.getByRole('button', { name: 'Clear all' }))
    await waitFor(() => expect(window.location.search).toBe(''))
    expect(screen.getByText('Sort: Price low to high')).toBeInTheDocument()
  })
})

describe('category dropdown (CR-035)', () => {
  it('lists categories from /api/categories, not the bestsellers response', async () => {
    const fetchMock = stubApi()
    renderApp()
    const select = await categorySelect()
    expect(optionLabels(select)).toEqual(['All categories', 'Analgesics', 'Vitamins'])
    expect(fetchMock.mock.calls.some(([url]) => url.endsWith('/api/categories'))).toBe(true)
  })

  it('selecting a category writes its slug to the URL and labels the chip', async () => {
    renderApp()
    await userEvent.selectOptions(await categorySelect(), 'Vitamins')
    expect(new URLSearchParams(window.location.search).get('category')).toBe('vitamins')
    expect(await screen.findByText('Category: Vitamins')).toBeInTheDocument()
  })

  it('shows a skeleton while categories load, then the dropdown', async () => {
    let release!: () => void
    const gate = new Promise<void>((r) => (release = r))
    stubApi({ categories: async () => (await gate, ok(categories)()) })
    renderApp()
    expect(screen.getByRole('status', { name: 'Loading categories' })).toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Category' })).not.toBeInTheDocument()

    release()
    expect(await categorySelect()).toBeInTheDocument()
    expect(screen.queryByRole('status', { name: 'Loading categories' })).not.toBeInTheDocument()
  })

  it('falls back to the hardcoded seeded list when /api/categories fails', async () => {
    window.history.replaceState(null, '', '/?category=cough-and-cold')
    stubApi({ categories: fail })
    renderApp()
    const select = await categorySelect()
    expect(optionLabels(select)).toEqual(['All categories', ...FALLBACK_CATEGORIES.map((c) => c.name)])
    expect(FALLBACK_CATEGORIES).toHaveLength(12)
    expect(await screen.findByText('Category: Cough & Cold')).toBeInTheDocument()
  })

  it('still lists categories when the bestsellers request fails', async () => {
    stubApi({ bestsellers: fail })
    renderApp()
    expect(optionLabels(await categorySelect())).toEqual(['All categories', 'Analgesics', 'Vitamins'])
  })

  it('shows the raw slug in the chip for a category the API does not know', async () => {
    window.history.replaceState(null, '', '/?category=not-a-category')
    renderApp()
    await categorySelect()
    expect(screen.getByText('Category: not-a-category')).toBeInTheDocument()
  })
})
