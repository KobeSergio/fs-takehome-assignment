import { useRef, useState } from 'react'
import { sendChat, type ChatMessage, type ChatProduct } from '../api'

interface Turn extends ChatMessage {
  products?: ChatProduct[]
  retrievalOnly?: boolean
}

const SUGGESTIONS = ['Something for a headache', 'Vitamins for kids', 'Relief for heartburn', 'An antihistamine for allergies']

export function ChatView() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const abort = useRef<AbortController | null>(null)
  const inputRef = useRef<HTMLInputElement | null>(null)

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
    <section className="view chat" aria-label="Chat">
      <div className="view-head">
        <div>
          <h2>Product assistant</h2>
          <p>Describe what you need. Answers only use products that are in stock right now.</p>
        </div>
      </div>
      <p className="disclaimer">
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
          <circle cx="8" cy="8" r="6.25" />
          <path d="M8 7.25v4M8 4.9v.1" strokeLinecap="round" />
        </svg>
        <span>Suggestions only, not medical advice. Consult a pharmacist or physician before choosing a medicine.</span>
      </p>

      {turns.length === 0 && (
        <div className="suggestions" aria-label="Example questions">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => {
                setInput(s)
                inputRef.current?.focus()
              }}
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <ul className="chat-log" aria-live="polite">
        {turns.map((t, i) => (
          <li key={i} className={`bubble ${t.role}`}>
            {t.role === 'assistant' && <span className="bubble-who">Assistant</span>}
            <div className="bubble-text">{t.content}</div>
            {t.retrievalOnly && <div className="notice">AI replies are off, showing search results only.</div>}
            {t.products && t.products.length > 0 && (
              <ul className="cards">
                {t.products.map((p) => (
                  <li key={p.id} className="card">
                    <div className="card-body">
                      <h3>
                        {p.name}
                        {p.requires_prescription ? <span className="rx">Rx</span> : <span className="otc">OTC</span>}
                      </h3>
                      <div className="generic">{p.generic_name}</div>
                      <div className="card-foot">
                        <div className="variant">
                          <span>{p.category}</span>
                          <span>{p.in_stock_units.toLocaleString()} in stock</span>
                        </div>
                        <div className="price">
                          <span className="from">from</span>
                          {p.cheapest_price}
                        </div>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
        {loading && (
          <li className="bubble assistant">
            <span className="bubble-who">Assistant</span>
            <span className="typing" role="status" aria-label="Thinking…">
              <i />
              <i />
              <i />
            </span>
          </li>
        )}
      </ul>
      {error && (
        <div className="alert" role="alert">
          <span>{error}</span>
        </div>
      )}
      <form className="chat-form" onSubmit={submit}>
        <input
          ref={inputRef}
          aria-label="Message"
          value={input}
          maxLength={2000}
          placeholder="e.g. something for a headache"
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" className="btn primary" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </section>
  )
}
