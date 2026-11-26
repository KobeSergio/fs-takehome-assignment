"""Product embeddings for the RAG chatbot (stage C).

Spec: docs/spec/08-chatbot.md. 384 dimensions = BAAI/bge-small-en-v1.5.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-26
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        """
        CREATE TABLE product_embeddings (
            product_id  BIGINT PRIMARY KEY REFERENCES products (id) ON DELETE CASCADE,
            content     TEXT NOT NULL,
            embedding   vector(384) NOT NULL,
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    # Cosine distance (<=>) matches how the model's vectors are compared.
    op.execute(
        "CREATE INDEX product_embeddings_embedding_idx "
        "ON product_embeddings USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    # The extension is left installed: other databases objects may depend on it.
    op.execute("DROP TABLE product_embeddings")
