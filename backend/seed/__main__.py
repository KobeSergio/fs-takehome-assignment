"""Seed the database with ~100k rows of representative pharma catalog and sales data.

Usage (from backend/):
    uv run python -m seed                          # fails if data already exists
    uv run python -m seed --reset                  # wipes all tables first
    uv run python -m seed --reset --profile x10    # 10x the brief's targets (~1M rows), for load and plan testing

Spec: docs/spec/03-seed.md
"""
from __future__ import annotations

import argparse
import bisect
import itertools
import random
import re
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

import psycopg
from faker import Faker

from app.config import settings
from seed.catalog_data import (
    BRAND_PREFIXES,
    BRAND_TAGS,
    CATEGORIES,
    DESCRIPTION_EXTRAS,
    MANUFACTURER_SUFFIXES,
    PACKS,
    REGIONS,
)

SEED = 42
ORDER_WINDOW_DAYS = 90
VARIANTS_PER_PRODUCT = ([1, 2, 3, 4], [0.2, 0.3, 0.3, 0.2])  # mean 2.5 -> ~2,500 variants
STATUS_WEIGHTS = (["completed", "pending", "cancelled"], [0.70, 0.20, 0.10])
# Mild business-hours weighting (hour 0..23).
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 2, 3, 5, 8, 9, 9, 8, 7, 8, 9, 9, 8, 6, 5, 4, 3, 2, 2, 1]
ZIPF_EXPONENT = 0.9  # popularity skew across variants; higher = more concentrated bestsellers
PRICE_DRIFT = (0.90, 1.10)  # historical unit_price vs today's effective price


@dataclass(frozen=True)
class Profile:
    manufacturers: int
    products: int
    orders: int
    items_per_order: tuple[list[int], list[float]]  # (choices, weights) for lines per order


# Lines per order. The default overshoots the brief's ~75k items so the total clears 100k rows (CR-030); the x10
# profile keeps the brief's own ratio (~3.75 lines per order) so every table is ten times the brief's target.
ITEMS_DEFAULT = ([1, 2, 3, 4, 5, 6, 7], [0.07, 0.11, 0.15, 0.18, 0.19, 0.16, 0.14])  # mean ~4.35
ITEMS_BRIEF = ([1, 2, 3, 4, 5, 6, 7], [0.15, 0.16, 0.17, 0.16, 0.14, 0.12, 0.10])  # mean ~3.74

PROFILES = {
    # ~110k rows: 25 manufacturers, 1,000 products, ~2.4k variants, 20,000 orders, ~87k order items.
    "default": Profile(manufacturers=25, products=1_000, orders=20_000, items_per_order=ITEMS_DEFAULT),
    # ~1M rows: 250 manufacturers, 10,000 products, ~24k variants, 200,000 orders, ~750k order items (CR-033).
    # Categories and regions are fixed lookup lists and stay at 12 and 6.
    "x10": Profile(manufacturers=250, products=10_000, orders=200_000, items_per_order=ITEMS_BRIEF),
}

# Children first (this order is used for wiping; loading uses the reverse).
TABLES = [
    "order_items",
    "orders",
    "product_variants",
    "products",
    "manufacturers",
    "therapeutic_categories",
    "regions",
]

CENT = Decimal("0.01")


def money(x: float | Decimal) -> Decimal:
    return Decimal(str(x)).quantize(CENT, rounding=ROUND_HALF_UP)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", "and")).strip("-")


@dataclass
class Variant:
    id: int
    product_id: int
    effective_price: Decimal


def sync_url() -> str:
    # psycopg wants a libpq URL, not the SQLAlchemy "+psycopg" dialect form.
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def build(fake: Faker, now: datetime, profile: Profile = PROFILES["default"]) -> dict[str, list[tuple]]:
    rows: dict[str, list[tuple]] = {t: [] for t in TABLES}

    for i, name in enumerate(REGIONS, start=1):
        rows["regions"].append((i, name, now, now))

    category_ids = {}
    for i, name in enumerate(CATEGORIES, start=1):
        category_ids[name] = i
        rows["therapeutic_categories"].append((i, name, slugify(name), now, now))

    names: set[str] = set()
    while len(names) < profile.manufacturers:
        names.add(f"{fake.last_name()} {random.choice(MANUFACTURER_SUFFIXES)}")
    for i, name in enumerate(sorted(names), start=1):
        rows["manufacturers"].append((i, name, random.randint(1, len(REGIONS)), now, now))

    variants: list[Variant] = []
    used_names: set[tuple[int, str]] = set()
    category_names = list(CATEGORIES)
    variant_id = 0
    for product_id in range(1, profile.products + 1):
        cat_name = category_names[(product_id - 1) % len(category_names)]
        cat = CATEGORIES[cat_name]
        generic, rx, forms = random.choice(cat["generics"])
        manufacturer_id = random.randint(1, profile.manufacturers)

        while True:
            brand = (random.choice(BRAND_PREFIXES) + random.choice(cat["suffixes"])).capitalize()
            brand += random.choice(BRAND_TAGS)
            if (manufacturer_id, brand) not in used_names:
                used_names.add((manufacturer_id, brand))
                break

        lo, hi = cat["price"]
        base_price = money(random.uniform(lo, hi))
        form_names = sorted({f for f, _ in forms})
        description = (
            f"{brand} ({generic}) is indicated for the {random.choice(cat['indications'])}. "
            f"Available as {', '.join(form_names)}. "
            f"{random.choice(DESCRIPTION_EXTRAS)}"
            + (" Prescription required; dispense only on a licensed physician's order." if rx else "")
        )
        image_url = None if random.random() < 0.05 else f"https://picsum.photos/seed/pharma-{product_id}/400/400"
        created = now - timedelta(days=random.randint(120, 900))
        rows["products"].append(
            (product_id, brand, generic, description, image_url, base_price, rx,
             category_ids[cat_name], manufacturer_id, created, created)
        )

        combos = [(f, s, p) for f, strengths in forms for s in strengths for p in PACKS[f]]
        n_variants = min(random.choices(*VARIANTS_PER_PRODUCT)[0], len(combos))
        for idx, (form, strength, pack) in enumerate(random.sample(combos, n_variants)):
            variant_id += 1
            # First variant sits at base price; others between -30% and +150% so effective >= 0.
            modifier = Decimal("0.00") if idx == 0 else money(float(base_price) * random.uniform(-0.3, 1.5))
            stock = 0 if random.random() < 0.05 else random.randint(1, 5_000)
            sku = f"{re.sub(r'[^A-Z]', '', brand.upper())[:4]}-{product_id:04d}-{idx + 1}"
            label = f"{strength} {form}, {pack}"
            rows["product_variants"].append(
                (variant_id, product_id, sku, label, modifier, stock, created, created)
            )
            variants.append(Variant(variant_id, product_id, base_price + modifier))

    # Zipf-like popularity: shuffle variants, weight rank r by 1 / r^s.
    ranked = variants[:]
    random.shuffle(ranked)
    cum_weights = list(itertools.accumulate(1 / (r ** ZIPF_EXPONENT) for r in range(1, len(ranked) + 1)))
    total_weight = cum_weights[-1]

    def pick_variant() -> Variant:
        return ranked[bisect.bisect_left(cum_weights, random.random() * total_weight)]

    order_item_id = 0
    for order_id in range(1, profile.orders + 1):
        # Uniform day in the last 90 days with a business-hours-weighted time. A time that would land
        # in the future (today, later hour) shifts back one day instead of re-drawing, so the random
        # stream -- and therefore every row count -- is identical regardless of when the seed runs.
        day = now - timedelta(days=random.randint(0, ORDER_WINDOW_DAYS - 1))
        created = day.replace(hour=random.choices(range(24), HOUR_WEIGHTS)[0],
                              minute=random.randint(0, 59), second=random.randint(0, 59), microsecond=0)
        if created > now:
            created -= timedelta(days=1)
        rows["orders"].append((order_id, random.choices(*STATUS_WEIGHTS)[0], created, created))

        n_items = random.choices(*profile.items_per_order)[0]
        chosen: dict[int, Variant] = {}
        while len(chosen) < n_items:
            v = pick_variant()
            chosen[v.id] = v
        for v in chosen.values():
            order_item_id += 1
            unit_price = money(float(v.effective_price) * random.uniform(*PRICE_DRIFT))
            rows["order_items"].append((order_item_id, order_id, v.id, random.randint(1, 10), unit_price, created))

    return rows


COLUMNS = {
    "regions": "id, name, created_at, updated_at",
    "therapeutic_categories": "id, name, slug, created_at, updated_at",
    "manufacturers": "id, name, region_id, created_at, updated_at",
    "products": "id, name, generic_name, description, image_url, base_price, requires_prescription, "
                "category_id, manufacturer_id, created_at, updated_at",
    "product_variants": "id, product_id, sku, label, price_modifier, stock_quantity, created_at, updated_at",
    "orders": "id, status, created_at, updated_at",
    "order_items": "id, order_id, variant_id, quantity, unit_price, created_at",
}


def load(conn: psycopg.Connection, rows: dict[str, list[tuple]]) -> None:
    with conn.cursor() as cur:
        for table in reversed(TABLES):  # parents before children
            # COPY writes explicit ids into GENERATED ALWAYS identity columns; sequence synced after.
            with cur.copy(f"COPY {table} ({COLUMNS[table]}) FROM STDIN") as copy:
                for row in rows[table]:
                    copy.write_row(row)
            cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT max(id) FROM {table}))")
        cur.execute("ANALYZE")  # fresh planner statistics so EXPLAIN reflects the real data


def summary(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        print("\nSeed summary\n------------")
        total = 0
        for table in reversed(TABLES):
            cur.execute(f"SELECT count(*) FROM {table}")
            n = cur.fetchone()[0]
            total += n
            print(f"{table:<24}{n:>8,}")
        print(f"{'TOTAL':<24}{total:>8,}")
        cur.execute("SELECT min(created_at), max(created_at) FROM orders")
        lo, hi = cur.fetchone()
        print(f"\norders.created_at min    {lo.isoformat()}\norders.created_at max    {hi.isoformat()}")
        cur.execute("SELECT status, count(*) FROM orders GROUP BY status ORDER BY 2 DESC")
        print("order status mix        " + ", ".join(f"{s}={n:,}" for s, n in cur.fetchall()))
        cur.execute("SELECT round(100.0 * avg(requires_prescription::int), 1) FROM products")
        print(f"Rx-only products        {cur.fetchone()[0]}%")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="wipe all tables before seeding")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="default",
                        help="dataset size: default (~110k rows) or x10 (~1M rows)")
    args = parser.parse_args()

    random.seed(SEED)
    Faker.seed(SEED)
    fake = Faker()

    started = time.perf_counter()
    with psycopg.connect(sync_url()) as conn:
        has_data = conn.execute("SELECT EXISTS (SELECT 1 FROM regions) OR EXISTS (SELECT 1 FROM orders)").fetchone()[0]
        if has_data and not args.reset:
            print("Database already contains data. Re-run with --reset to wipe and reseed.", file=sys.stderr)
            return 1
        if args.reset:
            # CASCADE also clears dependent tables added later (e.g. product_embeddings).
            conn.execute("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE")

        now = datetime.now(UTC).replace(second=0, microsecond=0)
        print(f"profile: {args.profile}", flush=True)
        load(conn, build(fake, now, PROFILES[args.profile]))
        conn.commit()
        summary(conn)

    print(f"\nSeeded in {time.perf_counter() - started:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
