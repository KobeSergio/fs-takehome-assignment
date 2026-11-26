import { afterEach, describe, expect, it, vi } from 'vitest'
import { buildSearchQuery, fetchBestsellers, searchProducts } from './api'

afterEach(() => vi.unstubAllGlobals())

describe('api client', () => {
  it('builds the search query string', () => {
    const qs = new URLSearchParams(
      buildSearchQuery({ q: '  para ', category: 'analgesics', sort: 'price_desc', page: 2, pageSize: 50 }),
    )
    expect(Object.fromEntries(qs)).toEqual({
      q: 'para',
      category: 'analgesics',
      sort: 'price_desc',
      page: '2',
      page_size: '50',
    })
  })

  it('omits empty q and category', () => {
    const qs = new URLSearchParams(
      buildSearchQuery({ q: ' ', category: '', sort: 'price_asc', page: 1, pageSize: 20 }),
    )
    expect(qs.has('q')).toBe(false)
    expect(qs.has('category')).toBe(false)
  })

  it('requests the right endpoints and throws on HTTP errors', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) })
    vi.stubGlobal('fetch', fetchMock)
    await searchProducts({ q: 'a', category: '', sort: 'price_asc', page: 1, pageSize: 10 })
    await fetchBestsellers(7)
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/products\/search\?q=a&sort=price_asc&page=1&page_size=10$/)
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/api\/analytics\/bestsellers\?days=7$/)

    fetchMock.mockResolvedValue({ ok: false, status: 500, statusText: 'Boom' })
    await expect(fetchBestsellers(30)).rejects.toThrow('500')
  })
})
