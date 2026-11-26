"""Core schema: lookup tables, catalog, orders.

Spec: docs/spec/01-data-model.md

Revision ID: 0001
Revises:
Create Date: 2026-11-26
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TABLES_WITH_UPDATED_AT = [
    "regions",
    "therapeutic_categories",
    "manufacturers",
    "products",
    "product_variants",
    "orders",
]


def upgrade() -> None:
    # Trigram support for case-insensitive substring search on product names.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # One shared trigger function keeps updated_at honest without relying on app code.
    op.execute(
        """
        CREATE FUNCTION set_updated_at() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at := now();
            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE TABLE regions (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name        TEXT NOT NULL UNIQUE,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE therapeutic_categories (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name        TEXT NOT NULL UNIQUE,
            slug        TEXT NOT NULL UNIQUE,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            -- kebab-case, and must contain a letter so a slug can never look like a numeric id
            CONSTRAINT therapeutic_categories_slug_format
                CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND slug ~ '[a-z]')
        )
        """
    )

    op.execute(
        """
        CREATE TABLE manufacturers (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name        TEXT NOT NULL UNIQUE,
            region_id   BIGINT NOT NULL REFERENCES regions (id) ON DELETE RESTRICT,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE products (
            id                     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name                   TEXT NOT NULL,
            generic_name           TEXT NOT NULL,
            description            TEXT NOT NULL,
            image_url              TEXT,
            base_price             NUMERIC(12, 2) NOT NULL CHECK (base_price >= 0),
            requires_prescription  BOOLEAN NOT NULL DEFAULT false,
            category_id            BIGINT NOT NULL REFERENCES therapeutic_categories (id) ON DELETE RESTRICT,
            manufacturer_id        BIGINT NOT NULL REFERENCES manufacturers (id) ON DELETE RESTRICT,
            created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT products_manufacturer_name_key UNIQUE (manufacturer_id, name)
        )
        """
    )

    op.execute(
        """
        CREATE TABLE product_variants (
            id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            product_id      BIGINT NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
            sku             TEXT NOT NULL UNIQUE,
            label           TEXT NOT NULL,
            -- may be negative (e.g. a smaller pack is cheaper than the base price)
            price_modifier  NUMERIC(12, 2) NOT NULL DEFAULT 0,
            stock_quantity  INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE orders (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            status      TEXT NOT NULL
                        CHECK (status IN ('pending', 'completed', 'cancelled')),
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    op.execute(
        """
        CREATE TABLE order_items (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            order_id    BIGINT NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
            variant_id  BIGINT NOT NULL REFERENCES product_variants (id) ON DELETE RESTRICT,
            quantity    INTEGER NOT NULL CHECK (quantity > 0),
            -- price actually paid per unit, snapshotted at order time
            unit_price  NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    for table in TABLES_WITH_UPDATED_AT:
        op.execute(
            f"""
            CREATE TRIGGER {table}_set_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION set_updated_at()
            """
        )


def downgrade() -> None:
    for table in [
        "order_items",
        "orders",
        "product_variants",
        "products",
        "manufacturers",
        "therapeutic_categories",
        "regions",
    ]:
        op.execute(f"DROP TABLE {table}")
    op.execute("DROP FUNCTION set_updated_at()")
    # pg_trgm is left installed: other objects in the database may depend on it.
