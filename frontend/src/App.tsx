import { useQuery } from '@tanstack/react-query'
import { fetchBestsellers } from './api'
import { useUrlState } from './useUrlState'
import { ProductsView } from './components/ProductsView'
import { BestsellersView } from './components/BestsellersView'
import { ChatView } from './components/ChatView'

export default function App() {
  const [state, update] = useUrlState()

  // Bestsellers response lists every category, so it doubles as the category source.
  const bestsellers = useQuery({
    queryKey: ['bestsellers', state.days],
    queryFn: ({ signal }) => fetchBestsellers(state.days, signal),
  })
  const categories = bestsellers.data?.categories ?? []

  return (
    <main>
      <h1>Pharmacy catalog</h1>
      <div className="tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={state.view === 'products'}
          onClick={() => update({ view: 'products' })}
        >
          Products
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={state.view === 'bestsellers'}
          onClick={() => update({ view: 'bestsellers' })}
        >
          Bestsellers
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={state.view === 'chat'}
          onClick={() => update({ view: 'chat' })}
        >
          Chat
        </button>
      </div>
      {state.view === 'products' && <ProductsView state={state} categories={categories} onChange={update} />}
      {state.view === 'bestsellers' && <BestsellersView state={state} query={bestsellers} onChange={update} />}
      {state.view === 'chat' && <ChatView />}
    </main>
  )
}
