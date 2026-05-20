from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

if TYPE_CHECKING:
    from app.models.concept import Concept


class TranslationSource(enum.StrEnum):
    manual = "manual"
    free_api = "free_api"
    ai = "ai"


class Translation(Base):
    """A word/phrase in a single language belonging to a Concept."""

    __tablename__ = "translations"
    __table_args__ = (UniqueConstraint("concept_id", "language", name="uq_translation_per_lang"),)

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    concept_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    language: Mapped[str] = mapped_column(String(8), nullable=False)
    word: Mapped[str] = mapped_column(String(500), nullable=False)
    ipa: Mapped[str | None] = mapped_column(String(200), nullable=True)
    definition: Mapped[str | None] = mapped_column(Text, nullable=True)
    # JSON list[str] for portability.
    synonyms: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    examples: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    audio_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source: Mapped[TranslationSource] = mapped_column(
        SAEnum(TranslationSource, name="translation_source"),
        nullable=False,
        default=TranslationSource.manual,
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    concept: Mapped[Concept] = relationship(back_populates="translations")
