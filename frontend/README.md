# Frontend

Vite + React + TypeScript + TanStack Query, plain CSS. Tabs for Products (search, category filter, price sort,
pagination, removable active-filter chips), Bestsellers and Chat. All UI state lives in the URL query string.

```bash
npm install
npm run dev        # http://localhost:5173, expects the API on http://localhost:8000 (override with VITE_API_URL)
npm test -- --run  # vitest
npm run build      # type-check + production bundle in dist/
```

Spec: [../docs/spec/06-frontend.md](../docs/spec/06-frontend.md).
