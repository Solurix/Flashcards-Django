from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TranslationCache(Base):
    """Cache of (source word, src→tgt) translations to avoid repeat upstream calls."""

    __tablename__ = "translation_cache"

    # sha256(source|src_lang|tgt_lang) hex digest — deterministic, lowercased word.
    hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    src_lang: Mapped[str] = mapped_column(String(8), nullable=False)
    tgt_lang: Mapped[str] = mapped_column(String(8), nullable=False)
    # Free-shaped payload — same structure regardless of provider:
    # { translation, ipa?, definition?, synonyms?, examples?, source: 'free_api'|'ai', confidence }
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
