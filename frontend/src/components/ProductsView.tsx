import { useEffect, useState } from 'react'
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { searchProducts, type BestsellerCategory, type ProductItem } from '../api'
import { PAGE_SIZES, type UrlState } from '../urlState'
import { useDebounced } from '../useDebounced'
import { ActiveFilters } from './ActiveFilters'

interface Props {
  state: UrlState
  categories: Pick<BestsellerCategory, 'category_id' | 'category_name' | 'category_slug'>[]
  onChange: (patch: Partial<UrlState>) => void
}

function ProductCard({ p }: { p: ProductItem }) {
  return (
    <li className="card">
      {p.image_url ? (
        <img src={p.image_url} alt={p.name} loading="lazy" />
      ) : (
        <div className="noimg" aria-label="No image">No image</div>
      )}
      <div className="card-body">
        <h3>
          {p.name}
          {p.requires_prescription && <span className="rx">Rx</span>}
        </h3>
        {p.generic_name && <div className="muted">{p.generic_name}</div>}
        <div className="muted">
          {p.category.name}
          {p.manufacturer ? ` · ${p.manufacturer.name}` : ''}
        </div>
        <div className="variant">
          {p.cheapest_variant.label} <code>{p.cheapest_variant.sku}</code>
        </div>
      </div>
      <div className="price">{p.cheapest_variant.effective_price}</div>
    </li>
  )
}

export function ProductsView({ state, categories, onChange }: Props) {
  const [text, setText] = useState(state.q)
  const debounced = useDebounced(text, 300)

  // URL -> input (back/forward, chip removal)
  const [seenQ, setSeenQ] = useState(state.q)
  if (seenQ !== state.q) {
    setSeenQ(state.q)
    setText(state.q)
  }
  // input (debounced) -> URL
  useEffect(() => {
    if (debounced !== state.q) onChange({ q: debounced })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced])

  const { data, isPending, isError, error, isFetching, refetch } = useQuery({
    queryKey: ['search', state.q.trim(), state.category, state.sort, state.page, state.pageSize],
    queryFn: ({ signal }) =>
      searchProducts(
        { q: state.q, category: state.category, sort: state.sort, page: state.page, pageSize: state.pageSize },
        signal,
      ),
    placeholderData: keepPreviousData,
  })

  const selected = categories.find((c) => c.category_slug === state.category || String(c.category_id) === state.category)

  return (
    <section>
      <div className="controls">
        <label>
          Search
          <input
            type="search"
            value={text}
            placeholder="Product name"
            onChange={(e) => setText(e.target.value)}
          />
        </label>
        <label>
          Category
          <select value={state.category} onChange={(e) => onChange({ category: e.target.value })}>
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.category_id} value={c.category_slug}>
                {c.category_name}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => onChange({ sort: state.sort === 'price_asc' ? 'price_desc' : 'price_asc' })}
          aria-label="Toggle price sort"
        >
          Price {state.sort === 'price_asc' ? '↑ low to high' : '↓ high to low'}
        </button>
        <label>
          Page size
          <select value={state.pageSize} onChange={(e) => onChange({ pageSize: Number(e.target.value) })}>
            {PAGE_SIZES.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ActiveFilters state={state} categoryName={selected?.category_name} onChange={onChange} />

      {isPending && <p className="status">Loading products…</p>}
      {isError && (
        <p className="status error" role="alert">
          Could not load products: {error.message}{' '}
          <button type="button" onClick={() => void refetch()}>Retry</button>
        </p>
      )}
      {data && (
        <>
          <p className="status" aria-live="polite">
            {data.total} {data.total === 1 ? 'product' : 'products'}
            {isFetching ? ' · updating…' : ''}
          </p>
          {data.items.length === 0 ? (
            <p className="status">No products match these filters.</p>
          ) : (
            <ul className="cards">
              {data.items.map((p) => (
                <ProductCard key={p.id} p={p} />
              ))}
            </ul>
          )}
          <nav className="pager" aria-label="Pagination">
            <button type="button" disabled={state.page <= 1} onClick={() => onChange({ page: state.page - 1 })}>
              Previous
            </button>
            <span>
              Page {data.page} of {Math.max(data.total_pages, 1)}
            </span>
            <button
              type="button"
              disabled={state.page >= data.total_pages}
              onClick={() => onChange({ page: state.page + 1 })}
            >
              Next
            </button>
          </nav>
        </>
      )}
    </section>
  )
}
