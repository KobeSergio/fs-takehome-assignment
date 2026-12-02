import { useQuery } from '@tanstack/react-query'
import { fetchCategories, type CategoryRef } from './api'

/** Categories change only on reseed, so keep them for a day, also while the Products tab is closed (CR-035). */
export const CATEGORIES_TTL_MS = 24 * 60 * 60 * 1000

/**
 * Shown when GET /api/categories fails, so filtering still works (D-06.1).
 * Mirrors backend/seed/catalog_data.py CATEGORIES (ids follow seed order); keep the two in sync.
 */
export const FALLBACK_CATEGORIES: CategoryRef[] = [
  { id: 1, name: 'Analgesics', slug: 'analgesics' },
  { id: 2, name: 'Antibiotics', slug: 'antibiotics' },
  { id: 3, name: 'Antihypertensives', slug: 'antihypertensives' },
  { id: 4, name: 'Antihistamines', slug: 'antihistamines' },
  { id: 5, name: 'Vitamins', slug: 'vitamins' },
  { id: 6, name: 'Antacids', slug: 'antacids' },
  { id: 7, name: 'Cough & Cold', slug: 'cough-and-cold' },
  { id: 8, name: 'Dermatologicals', slug: 'dermatologicals' },
  { id: 9, name: 'Ophthalmologicals', slug: 'ophthalmologicals' },
  { id: 10, name: 'Antidiabetics', slug: 'antidiabetics' },
  { id: 11, name: 'Antifungals', slug: 'antifungals' },
  { id: 12, name: 'Cardiovascular', slug: 'cardiovascular' },
].sort((a, b) => a.name.localeCompare(b.name))

/** Category list for the dropdown. The fallback is only rendered, never cached, so a later fetch replaces it. */
export function useCategories(): { categories: CategoryRef[]; isPending: boolean } {
  const query = useQuery({
    queryKey: ['categories'],
    queryFn: ({ signal }) => fetchCategories(signal),
    select: (d) => d.items,
    staleTime: CATEGORIES_TTL_MS,
    gcTime: CATEGORIES_TTL_MS,
  })
  return {
    categories: query.data ?? (query.isError ? FALLBACK_CATEGORIES : []),
    isPending: query.isPending,
  }
}
