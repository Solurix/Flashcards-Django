"""create decks, concepts, translations

Revision ID: 0002_decks_concepts_translations
Revises: 0001_users
Create Date: 2026-05-19

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_decks_concepts_translations"
down_revision: Union[str, None] = "0001_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "decks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("languages", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_decks_user_id", "decks", ["user_id"])

    op.create_table(
        "concepts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "deck_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("decks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("fsrs_difficulty", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fsrs_stability", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fsrs_reps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fsrs_state", sa.Text(), nullable=False, server_default="new"),
        sa.Column("fsrs_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_concepts_deck_id", "concepts", ["deck_id"])

    translation_source = sa.Enum(
        "manual", "free_api", "ai", name="translation_source"
    )
    translation_source.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "translations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "concept_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("concepts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("word", sa.String(length=500), nullable=False),
        sa.Column("ipa", sa.String(length=200), nullable=True),
        sa.Column("definition", sa.Text(), nullable=True),
        sa.Column("synonyms", postgresql.JSONB(), nullable=True),
        sa.Column("examples", postgresql.JSONB(), nullable=True),
        sa.Column("audio_url", sa.String(length=500), nullable=True),
        sa.Column("source", translation_source, nullable=False, server_default="manual"),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("concept_id", "language", name="uq_translation_per_lang"),
    )
    op.create_index("ix_translations_concept_id", "translations", ["concept_id"])


def downgrade() -> None:
    op.drop_index("ix_translations_concept_id", table_name="translations")
    op.drop_table("translations")
    sa.Enum(name="translation_source").drop(op.get_bind(), checkfirst=True)
    op.drop_index("ix_concepts_deck_id", table_name="concepts")
    op.drop_table("concepts")
    op.drop_index("ix_decks_user_id", table_name="decks")
    op.drop_table("decks")
