import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ChatView } from './ChatView'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('ChatView', () => {
  it('sends a message and renders reply, product cards, Rx badge and retrieval-only notice', async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      json: async () => ({
        reply: 'Try these.',
        mode: 'retrieval_only',
        products: [
          { id: 1, name: 'Painex', generic_name: 'ibuprofen', category: 'Analgesics', requires_prescription: true, in_stock_units: 4, cheapest_price: '12.50' },
        ],
      }),
    }))
    vi.stubGlobal('fetch', fetchMock)
    render(<ChatView />)

    await userEvent.type(screen.getByLabelText('Message'), 'something for headache')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByText('Try these.')).toBeInTheDocument()
    expect(screen.getByText('Painex')).toBeInTheDocument()
    expect(screen.getByText('Rx')).toBeInTheDocument()
    expect(screen.getByText('12.50')).toBeInTheDocument()
    expect(screen.getByText(/search results only/)).toBeInTheDocument()
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string)
    expect(body.messages).toEqual([{ role: 'user', content: 'something for headache' }])
  })
})
