import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App'

const bestsellers = {
  window_days: 30,
  limit: 10,
  categories: [{ category_id: 1, category_name: 'Analgesics', category_slug: 'analgesics', products: [] }],
}
const search = { items: [], page: 1, page_size: 20, total: 0, total_pages: 0 }

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => ({
      ok: true,
      json: async () => (url.includes('bestsellers') ? bestsellers : search),
    })),
  )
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
