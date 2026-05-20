from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

if TYPE_CHECKING:
    from app.models.deck import Deck
    from app.models.translation import Translation


class Concept(Base):
    """A single unit of meaning in a deck. Has one Translation per deck language."""

    __tablename__ = "concepts"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    deck_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("decks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # FSRS state — initialized to "new" sentinel values; updated each review.
    fsrs_difficulty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fsrs_stability: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fsrs_reps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fsrs_state: Mapped[str] = mapped_column(
        Text, default="new", nullable=False
    )  # new | learning | review | relearning
    fsrs_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    deck: Mapped[Deck] = relationship(back_populates="concepts")
    translations: Mapped[list[Translation]] = relationship(
        back_populates="concept",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
