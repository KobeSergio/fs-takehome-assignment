import { useRef, useState } from 'react'
import { sendChat, type ChatMessage, type ChatProduct } from '../api'

interface Turn extends ChatMessage {
  products?: ChatProduct[]
  retrievalOnly?: boolean
}

export function ChatView() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const abort = useRef<AbortController | null>(null)

  async function submit(e: React.SyntheticEvent) {
    e.preventDefault()
    const content = input.trim()
    if (!content || loading) return
    const next: Turn[] = [...turns, { role: 'user', content }]
    setTurns(next)
    setInput('')
    setError(null)
    setLoading(true)
    abort.current = new AbortController()
    try {
      const res = await sendChat(
        next.slice(-20).map(({ role, content }) => ({ role, content })),
        abort.current.signal,
      )
      setTurns([
        ...next,
        { role: 'assistant', content: res.reply, products: res.products, retrievalOnly: res.mode === 'retrieval_only' },
      ])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="chat" aria-label="Chat">
      <p className="muted">Ask for product suggestions. This is not medical advice; consult a pharmacist or physician.</p>
      <ul className="chat-log" aria-live="polite">
        {turns.map((t, i) => (
          <li key={i} className={`bubble ${t.role}`}>
            <div className="bubble-text">{t.content}</div>
            {t.retrievalOnly && (
              <div className="muted notice">AI replies are off, showing search results only.</div>
            )}
            {t.products && t.products.length > 0 && (
              <ul className="cards">
                {t.products.map((p) => (
                  <li key={p.id} className="card">
                    <div className="card-body">
                      <h3>
                        {p.name}
                        {p.requires_prescription && <span className="rx">Rx</span>}
                      </h3>
                      <div className="muted">
                        {p.generic_name} · {p.category} · {p.in_stock_units} in stock
                      </div>
                    </div>
                    <div className="price">{p.cheapest_price}</div>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
        {loading && <li className="bubble assistant status">Thinking…</li>}
      </ul>
      {error && (
        <p className="status error" role="alert">
          {error}
        </p>
      )}
      <form className="chat-form" onSubmit={submit}>
        <input
          aria-label="Message"
          value={input}
          maxLength={2000}
          placeholder="e.g. something for a headache"
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </section>
  )
}
