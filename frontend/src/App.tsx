import { useQuery } from '@tanstack/react-query'
import { fetchBestsellers } from './api'
import { useUrlState } from './useUrlState'
import { ProductsView } from './components/ProductsView'
import { BestsellersView } from './components/BestsellersView'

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
      </div>
      {state.view === 'products' ? (
        <ProductsView state={state} categories={categories} onChange={update} />
      ) : (
        <BestsellersView state={state} query={bestsellers} onChange={update} />
      )}
    </main>
  )
}
