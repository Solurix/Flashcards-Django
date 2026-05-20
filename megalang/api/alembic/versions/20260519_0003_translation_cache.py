"""create translation_cache

Revision ID: 0003_translation_cache
Revises: 0002_decks_concepts_translations
Create Date: 2026-05-19

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_translation_cache"
down_revision: Union[str, None] = "0002_decks_concepts_translations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "translation_cache",
        sa.Column("hash", sa.String(length=64), primary_key=True),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("src_lang", sa.String(length=8), nullable=False),
        sa.Column("tgt_lang", sa.String(length=8), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_translation_cache_src_tgt", "translation_cache", ["src_lang", "tgt_lang"]
    )


def downgrade() -> None:
    op.drop_index("ix_translation_cache_src_tgt", table_name="translation_cache")
    op.drop_table("translation_cache")
