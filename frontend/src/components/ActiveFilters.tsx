import { DEFAULT_STATE, type UrlState } from '../urlState'

interface Props {
  state: UrlState
  categoryName: string | undefined
  onChange: (patch: Partial<UrlState>) => void
}

export function ActiveFilters({ state, categoryName, onChange }: Props) {
  const chips: { key: string; label: string; clear: Partial<UrlState> }[] = []
  if (state.q.trim()) {
    chips.push({ key: 'q', label: `Search: "${state.q.trim()}"`, clear: { q: '' } })
  }
  if (state.category) {
    chips.push({
      key: 'category',
      label: `Category: ${categoryName ?? state.category}`,
      clear: { category: '' },
    })
  }
  chips.push({
    key: 'sort',
    label: `Sort: ${state.sort === 'price_asc' ? 'Price low to high' : 'Price high to low'}`,
    clear: { sort: DEFAULT_STATE.sort },
  })
  chips.push({
    key: 'pageSize',
    label: `Page size: ${state.pageSize}`,
    clear: { pageSize: DEFAULT_STATE.pageSize },
  })

  const clearAll: Partial<UrlState> = {
    q: '',
    category: '',
    sort: DEFAULT_STATE.sort,
    pageSize: DEFAULT_STATE.pageSize,
  }

  return (
    <div className="chips" role="region" aria-label="Active filters">
      <span className="chips-title">Active filters:</span>
      {chips.map((c) => (
        <span className="chip" key={c.key}>
          {c.label}
          <button type="button" aria-label={`Remove filter ${c.label}`} onClick={() => onChange(c.clear)}>
            ×
          </button>
        </span>
      ))}
      <button type="button" className="link" onClick={() => onChange(clearAll)}>
        Clear all
      </button>
    </div>
  )
}
