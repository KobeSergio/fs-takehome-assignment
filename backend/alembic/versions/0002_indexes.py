"""Indexes for the two API endpoints and for foreign-key integrity checks.

Spec: docs/spec/01-data-model.md (Indexes). Each index states the access pattern it serves.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-26
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INDEXES = {
    # Search `q`: case-insensitive substring match (ILIKE '%q%') can't use a B-tree; trigrams can.
    "products_name_trgm_idx": "CREATE INDEX products_name_trgm_idx ON products USING gin (name gin_trgm_ops)",
    # Search category filter and the bestsellers products -> category join.
    "products_category_id_idx": "CREATE INDEX products_category_id_idx ON products (category_id)",
    # FK check when deleting/updating a manufacturer.
    "products_manufacturer_id_idx": "CREATE INDEX products_manufacturer_id_idx ON products (manufacturer_id)",
    # Search: cheapest variant per product read from the index alone (index-only scan).
    "product_variants_product_id_idx": (
        "CREATE INDEX product_variants_product_id_idx "
        "ON product_variants (product_id) INCLUDE (price_modifier, id)"
    ),
    # Bestsellers: only completed orders, range-scanned by created_at for the N-day window.
    "orders_completed_created_at_idx": (
        "CREATE INDEX orders_completed_created_at_idx "
        "ON orders (created_at) WHERE status = 'completed'"
    ),
    # Bestsellers: order -> its items with quantity, index-only; also enforces one line per SKU per order.
    "order_items_order_variant_key": (
        "CREATE UNIQUE INDEX order_items_order_variant_key "
        "ON order_items (order_id, variant_id) INCLUDE (quantity)"
    ),
    # FK check when deleting a variant (otherwise a full scan of order_items).
    "order_items_variant_id_idx": "CREATE INDEX order_items_variant_id_idx ON order_items (variant_id)",
    # FK check when deleting a region.
    "manufacturers_region_id_idx": "CREATE INDEX manufacturers_region_id_idx ON manufacturers (region_id)",
}


def upgrade() -> None:
    for ddl in INDEXES.values():
        op.execute(ddl)
    # Promote the unique index to a named table constraint so it shows up as one in \d order_items.
    op.execute(
        "ALTER TABLE order_items ADD CONSTRAINT order_items_order_variant_key "
        "UNIQUE USING INDEX order_items_order_variant_key"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE order_items DROP CONSTRAINT order_items_order_variant_key")
    for name in INDEXES:
        if name != "order_items_order_variant_key":
            op.execute(f"DROP INDEX {name}")
