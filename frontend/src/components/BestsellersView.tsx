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
    <section className="view" aria-labelledby="bs-title">
      <div className="view-head">
        <div>
          <h2 id="bs-title">Bestsellers</h2>
          <p>Top 10 products per therapeutic category by units sold, counting completed orders only.</p>
        </div>
        <div className="field">
          Window
          <div className="segmented" role="group" aria-label="Sales window">
            {DAYS_OPTIONS.map((d) => (
              <button key={d} type="button" aria-pressed={state.days === d} onClick={() => onChange({ days: d })}>
                Last {d} days
              </button>
            ))}
          </div>
        </div>
      </div>

      {isPending && (
        <div className="bs-grid" aria-hidden="true">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="bs-category">
              <div className="sk w40" />
              <div className="sk w80" />
              <div className="sk w60" />
              <div className="sk w80" />
            </div>
          ))}
        </div>
      )}
      {isError && (
        <div className="alert" role="alert">
          <span>Could not load bestsellers: {error.message}</span>
          <button type="button" className="btn" onClick={() => void refetch()}>
            Retry
          </button>
        </div>
      )}
      {data && data.categories.length === 0 && (
        <div className="empty">
          <h3>No categories yet</h3>
          <p>Seed the database to see bestsellers.</p>
        </div>
      )}
      {data && data.categories.length > 0 && (
        <div className="bs-grid">
          {data.categories.map((c) => {
            const top = c.products[0]?.units_sold ?? 0
            const total = c.products.reduce((sum, p) => sum + p.units_sold, 0)
            return (
              <article className="bs-category" key={c.category_id}>
                <div className="bs-head">
                  <h3>{c.category_name}</h3>
                  {c.products.length > 0 && <span>{total.toLocaleString()} units in top {c.products.length}</span>}
                </div>
                {c.products.length === 0 ? (
                  <p className="muted">No sales in this window.</p>
                ) : (
                  <ol className="bs-list">
                    {c.products.map((p) => (
                      <li key={p.product_id}>
                        <span className="rank">#{p.rank}</span>
                        <span className="bs-name">
                          <span>{p.product_name}</span>
                          <span className="bs-bar" aria-hidden="true">
                            <i style={{ width: `${top ? (p.units_sold / top) * 100 : 0}%` }} />
                          </span>
                        </span>
                        <span className="units">{p.units_sold.toLocaleString()} units</span>
                      </li>
                    ))}
                  </ol>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
