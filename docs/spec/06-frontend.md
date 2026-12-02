# Frontend (Stage B)

> Part of the [spec index](README.md).

Vite + React + TS. Search input (debounced), category dropdown *(CR-035)*, price asc/desc toggle, pagination, active-filter chips (removable), bestsellers tab; chat panel added in stage C. All state in URL query string. API CORS allows `http://localhost:5173`.

## Category dropdown *(CR-035)*

- Options come from `GET /api/categories` ([02-api.md](02-api.md)); the option value is the slug. The active-filter chip reads the category name from the same data.
- React Query cache: `staleTime` and `gcTime` both 24 h, so the list is fetched at most once a day. `gcTime` matters because the default (5 min) would drop the list when the user leaves the Products tab.
- Loading: the `<select>` is replaced by a skeleton block of the same size (existing `.sk` pulse style); the "Category" label stays. The chip shows the raw slug until names load.
- Error (after React Query's default retries): the dropdown falls back to a hardcoded list of the 12 seeded categories (name + slug, mirroring `backend/seed/catalog_data.py`). The fallback is only rendered, never written into the query cache, so a later successful fetch replaces it. A `?category=` already in the URL keeps filtering.
- The Bestsellers tab keeps using the categories in its own response; it no longer doubles as the dropdown's source.

## Decisions

### D-06.1 Hardcoded category fallback on error *(CR-035)*
Categories change only on reseed, and an empty dropdown would block filtering whenever `/api/categories` fails. The frontend bundles the seeded list as a fallback. **Rejected:** a dropdown with only "All categories" (filtering lost until reload); a retry button (more UI for a rare failure). **Cost:** the fallback must be kept in sync with `backend/seed/catalog_data.py` if categories change.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-035 | 2026-12-02 | — | Category dropdown loads from `GET /api/categories` (24 h client cache), shows a skeleton while loading, and falls back to a hardcoded seeded list on error | The dropdown no longer depends on the bestsellers query, and filtering keeps working if the call fails | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
