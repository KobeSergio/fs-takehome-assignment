import { useQuery } from '@tanstack/react-query'
import { fetchBestsellers } from './api'
import { useUrlState } from './useUrlState'
import type { View } from './urlState'
import { ProductsView } from './components/ProductsView'
import { BestsellersView } from './components/BestsellersView'
import { ChatView } from './components/ChatView'

const TABS: { view: View; label: string }[] = [
  { view: 'products', label: 'Products' },
  { view: 'bestsellers', label: 'Bestsellers' },
  { view: 'chat', label: 'Chat' },
]

function BrandMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="var(--accent)" />
      <g transform="rotate(-45 16 16)">
        <rect x="6" y="11.5" width="20" height="9" rx="4.5" fill="var(--accent-ink)" />
        <path d="M16 11.5h5.5a4.5 4.5 0 0 1 0 9H16z" fill="var(--accent-soft)" />
      </g>
    </svg>
  )
}

export default function App() {
  const [state, update] = useUrlState()

  // Bestsellers response lists every category, so it doubles as the category source.
  const bestsellers = useQuery({
    queryKey: ['bestsellers', state.days],
    queryFn: ({ signal }) => fetchBestsellers(state.days, signal),
  })
  const categories = bestsellers.data?.categories ?? []

  return (
    <>
      <a className="skip" href="#content">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <BrandMark />
            <div>
              <h1>Pharmacy catalog</h1>
              <p>Back-of-house products and sales</p>
            </div>
          </div>
          <nav className="tabs" role="tablist" aria-label="Sections">
            {TABS.map((t) => (
              <button
                key={t.view}
                type="button"
                role="tab"
                aria-selected={state.view === t.view}
                onClick={() => update({ view: t.view })}
              >
                {t.label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main id="content">
        {state.view === 'products' && <ProductsView state={state} categories={categories} onChange={update} />}
        {state.view === 'bestsellers' && <BestsellersView state={state} query={bestsellers} onChange={update} />}
        {state.view === 'chat' && <ChatView />}
      </main>
    </>
  )
}
