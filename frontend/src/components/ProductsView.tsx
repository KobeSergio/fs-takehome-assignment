import { useEffect, useState } from 'react'
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { searchProducts, type ProductItem } from '../api'
import { useCategories } from '../categories'
import { PAGE_SIZES, type UrlState } from '../urlState'
import { useDebounced } from '../useDebounced'
import { ActiveFilters } from './ActiveFilters'

interface Props {
  state: UrlState
  onChange: (patch: Partial<UrlState>) => void
}

function SearchIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
      <circle cx="7" cy="7" r="4.75" />
      <path d="m10.5 10.5 3.25 3.25" strokeLinecap="round" />
    </svg>
  )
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
          {p.requires_prescription ? <span className="rx">Rx</span> : <span className="otc">OTC</span>}
        </h3>
        {p.generic_name && <div className="generic">{p.generic_name}</div>}
        <div className="muted">
          {p.category.name}
          {p.manufacturer ? ` · ${p.manufacturer.name}` : ''}
        </div>
        <div className="card-foot">
          <div className="variant">
            <span>{p.cheapest_variant.label}</span>
            <code>{p.cheapest_variant.sku}</code>
          </div>
          <div className="price">
            <span className="from">from</span>
            {p.cheapest_variant.effective_price}
          </div>
        </div>
      </div>
    </li>
  )
}

function SkeletonCards({ count }: { count: number }) {
  return (
    <ul className="cards" aria-hidden="true">
      {Array.from({ length: count }, (_, i) => (
        <li key={i} className="card skeleton">
          <div className="noimg" />
          <div className="card-body">
            <div className="sk w60" />
            <div className="sk w40" />
            <div className="sk w80" />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function ProductsView({ state, onChange }: Props) {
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

  const { categories, isPending: categoriesPending } = useCategories()
  const selected = categories.find((c) => c.slug === state.category || String(c.id) === state.category)

  return (
    <section className="view" aria-labelledby="products-title">
      <div className="view-head">
        <div>
          <h2 id="products-title">Products</h2>
          <p>Search by product name, filter by therapeutic category, and sort by the cheapest variant's price.</p>
        </div>
      </div>

      <div className="toolbar">
        <label className="field search">
          Search
          <span className="search-wrap">
            <SearchIcon />
            <input
              type="search"
              value={text}
              placeholder="Product name, e.g. gesic"
              onChange={(e) => setText(e.target.value)}
            />
          </span>
        </label>
        <label className="field">
          Category
          {categoriesPending ? (
            <span className="sk sk-select" role="status" aria-label="Loading categories" />
          ) : (
            <select value={state.category} onChange={(e) => onChange({ category: e.target.value })}>
              <option value="">All categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.slug}>
                  {c.name}
                </option>
              ))}
            </select>
          )}
        </label>
        <div className="field">
          Price
          <button
            type="button"
            className="btn"
            onClick={() => onChange({ sort: state.sort === 'price_asc' ? 'price_desc' : 'price_asc' })}
            aria-label="Toggle price sort"
          >
            {state.sort === 'price_asc' ? '↑ Low to high' : '↓ High to low'}
          </button>
        </div>
        <label className="field">
          Per page
          <select value={state.pageSize} onChange={(e) => onChange({ pageSize: Number(e.target.value) })}>
            {PAGE_SIZES.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ActiveFilters state={state} categoryName={selected?.name} onChange={onChange} />

      {isPending && <SkeletonCards count={6} />}
      {isError && (
        <div className="alert" role="alert">
          <span>Could not load products: {error.message}</span>
          <button type="button" className="btn" onClick={() => void refetch()}>
            Retry
          </button>
        </div>
      )}
      {data && (
        <>
          <p className="status" aria-live="polite">
            <b>{data.total.toLocaleString()}</b> {data.total === 1 ? 'product' : 'products'}
            {isFetching && <span className="updating"> · updating…</span>}
          </p>
          {data.items.length === 0 ? (
            <div className="empty">
              <h3>No products match these filters</h3>
              <p>Try a shorter search term, another category, or clear the filters above.</p>
            </div>
          ) : (
            <ul className="cards">
              {data.items.map((p) => (
                <ProductCard key={p.id} p={p} />
              ))}
            </ul>
          )}
          {(data.total_pages > 1 || state.page > 1) && (
            <nav className="pager" aria-label="Pagination">
              <button
                type="button"
                className="btn"
                disabled={state.page <= 1}
                onClick={() => onChange({ page: state.page - 1 })}
              >
                ← Previous
              </button>
              <span>
                Page {data.page} of {Math.max(data.total_pages, 1)}
              </span>
              <button
                type="button"
                className="btn"
                disabled={state.page >= data.total_pages}
                onClick={() => onChange({ page: state.page + 1 })}
              >
                Next →
              </button>
            </nav>
          )}
        </>
      )}
    </section>
  )
}
