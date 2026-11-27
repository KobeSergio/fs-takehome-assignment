# Seed

> Part of the [spec index](README.md).

Command: `python -m seed` (wrapped as `make seed`).

- *(CR-033)* `--profile x10` (wrapped as `make seed-x10`, always with `--reset`) loads 10x the brief's targets: 250 manufacturers, 10,000 products, ~24k variants, 200,000 orders, ~750k order items (≈3.75 lines per order, the brief's ratio). Categories and regions are unchanged. For load and query-plan testing; the README Seed Summary stays on the default profile.

- Targets: 12 categories, ~6 regions, 25 manufacturers, 1,000 products, ~2,500 variants (1–4 per product), 20,000 orders, ~87,000 order items (the brief's ~75,000 raised so the total clears 100,000 rows) *(CR-030)*.
- *(CR-011)* Refuses to run on a non-empty DB; `--reset` truncates (RESTART IDENTITY CASCADE) and reseeds. Row counts are identical on every run; only timestamps move with the run date *(CR-026)*.
- `Faker.seed(42)`, `random.seed(42)` → reproducible.
- **Realistic names** [Δ] *(CR-008)*: curated generic names per category (e.g. Analgesics → Paracetamol, Ibuprofen, Mefenamic Acid…) + brand names synthesized from syllable stems so `q` searches return meaningful partial matches.
- **Template descriptions** [Δ] *(CR-008)*: per-category indication templates + dosage form + Faker variety (makes search and RAG meaningful).
- Variants: realistic labels (strength × form × pack size); `price_modifier` chosen so effective price stays ≥ 0; stock 0–5,000 with ~5% out of stock.
- `requires_prescription` comes from a per-generic flag in the curated catalog (antibiotics, antihypertensives, antidiabetics, statins etc. are Rx; OTC analgesics, antihistamines, vitamins etc. are not) *(CR-019)*. This yields roughly half of products Rx-only (51.4% with seed 42), not the originally planned ~25%.
- Orders: `created_at` uniform over the last 90 days with mild business-hours weighting; status 70/20/10 completed/pending/cancelled.
- Order items: 1–7 distinct variants per order (avg ≈ 4.35 *(CR-030)*); variant chosen by **Zipf-skewed popularity** [Δ] *(CR-009)* so bestsellers are meaningful; quantity 1–10.
- `unit_price` = current effective price × random drift in [0.90, 1.10] [Δ] *(CR-010)* (demonstrates the historical-price snapshot).
- Loads via `COPY`; prints final row counts and `min/max(orders.created_at)` (copied into README Seed Summary).


## Decisions

### D-03.1 Bulk load with COPY
~100k rows in seconds. **Rejected:** row-by-row INSERT (minutes) or ORM bulk insert (slower, hides SQL).

### D-03.2 Refuse to reseed a non-empty DB
Prevents silent duplication; `--reset` is explicit.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-033 | 2026-11-27 | — | `--profile x10` seed profile and `make seed-x10`: 10x manufacturers, products and orders, ~750k order items | See how the queries and indexes behave at ten times the required size | — |
| CR-030 | 2026-11-27 | — | Items per order raised from ≈3.75 to ≈4.35: ~87k order items, ~110k rows in total (was 96.6k) | The brief asks for approximately 100,000 rows; the seed should not land under that figure | — |
| CR-026 | 2026-11-26 | — | `--reset` truncates with CASCADE; order timestamps never re-drawn (future times shift back a day) | Reset must work once chatbot tables exist; row counts identical on every run | — |
| CR-019 | 2026-11-26 | — | Rx share follows curated per-generic flags (~51%) instead of a flat ~25% | Realism: whether a drug needs a prescription is a property of the drug, not random | — |
| CR-011 | 2026-11-26 | — | `--reset` guard | Re-running must never double the data | — |
| CR-010 | 2026-11-26 | — | `unit_price` drift ±10% from current price | Makes the price snapshot (D-01.1) observable | — |
| CR-009 | 2026-11-26 | — | Zipf-skewed variant popularity | Bestsellers stand out like real sales | — |
| CR-008 | 2026-11-26 | — | Curated drug names + per-category template descriptions | Meaningful `q` searches and chatbot retrieval | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
