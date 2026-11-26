import type { UseQueryResult } from '@tanstack/react-query'
import type { BestsellersResponse } from '../api'
import { DAYS_OPTIONS, type UrlState } from '../urlState'

interface Props {
  state: UrlState
  query: UseQueryResult<BestsellersResponse>
  onChange: (patch: Partial<UrlState>) => void
}

export function BestsellersView({ state, query, onChange }: Props) {
  const { data, isPending, isError, error, refetch } = query
  return (
    <section>
      <div className="controls">
        <label>
          Window
          <select value={state.days} onChange={(e) => onChange({ days: Number(e.target.value) })}>
            {DAYS_OPTIONS.map((d) => (
              <option key={d} value={d}>
                Last {d} days
              </option>
            ))}
          </select>
        </label>
      </div>
      {isPending && <p className="status">Loading bestsellers…</p>}
      {isError && (
        <p className="status error" role="alert">
          Could not load bestsellers: {error.message}{' '}
          <button type="button" onClick={() => void refetch()}>Retry</button>
        </p>
      )}
      {data && data.categories.length === 0 && <p className="status">No categories.</p>}
      {data?.categories.map((c) => (
        <div className="bs-category" key={c.category_id}>
          <h3>{c.category_name}</h3>
          {c.products.length === 0 ? (
            <p className="muted">No sales in this window.</p>
          ) : (
            <ol className="bs-list">
              {c.products.map((p) => (
                <li key={p.product_id}>
                  <span className="rank">#{p.rank}</span>
                  <span className="bs-name">{p.product_name}</span>
                  <span className="units">{p.units_sold} units</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      ))}
    </section>
  )
}
