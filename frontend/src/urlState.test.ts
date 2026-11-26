import { describe, expect, it } from 'vitest'
import { DEFAULT_STATE, parseState, serializeState } from './urlState'

describe('url state', () => {
  it('round-trips non-default state', () => {
    const s = { ...DEFAULT_STATE, view: 'bestsellers' as const, q: 'a b&c', category: 'vitamins', sort: 'price_desc' as const, page: 3, pageSize: 50, days: 90 }
    expect(parseState(serializeState(s))).toEqual(s)
  })

  it('serializes defaults to an empty query string', () => {
    expect(serializeState(DEFAULT_STATE)).toBe('')
    expect(parseState('')).toEqual(DEFAULT_STATE)
  })

  it('falls back to defaults on invalid values', () => {
    expect(parseState('?page=-4&page_size=7&sort=x&days=5')).toEqual(DEFAULT_STATE)
  })
})
