from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db import get_db
from app.models.concept import Concept
from app.models.deck import Deck
from app.models.user import User
from app.schemas.deck import DeckCreate, DeckRead, DeckUpdate, DeckWithCounts

router = APIRouter(prefix="/decks", tags=["decks"])


async def _get_owned_deck(deck_id: uuid.UUID, user: User, db: AsyncSession) -> Deck:
    deck = await db.scalar(select(Deck).where(Deck.id == deck_id))
    if deck is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deck not found")
    if deck.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your deck")
    return deck


@router.get("", response_model=list[DeckWithCounts])
async def list_decks(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DeckWithCounts]:
    stmt = (
        select(Deck, func.count(Concept.id).label("concept_count"))
        .outerjoin(Concept, Concept.deck_id == Deck.id)
        .where(Deck.user_id == current_user.id)
        .group_by(Deck.id)
        .order_by(Deck.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        DeckWithCounts(**DeckRead.model_validate(deck).model_dump(), concept_count=count or 0)
        for deck, count in rows
    ]


@router.post("", response_model=DeckRead, status_code=status.HTTP_201_CREATED)
async def create_deck(
    body: DeckCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Deck:
    deck = Deck(
        user_id=current_user.id,
        name=body.name,
        description=body.description,
        languages=body.languages,
    )
    db.add(deck)
    await db.commit()
    await db.refresh(deck)
    return deck


@router.get("/{deck_id}", response_model=DeckRead)
async def get_deck(
    deck_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Deck:
    return await _get_owned_deck(deck_id, current_user, db)


@router.patch("/{deck_id}", response_model=DeckRead)
async def update_deck(
    deck_id: uuid.UUID,
    body: DeckUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Deck:
    deck = await _get_owned_deck(deck_id, current_user, db)
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(deck, k, v)
    await db.commit()
    await db.refresh(deck)
    return deck


@router.delete("/{deck_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deck(
    deck_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    deck = await _get_owned_deck(deck_id, current_user, db)
    await db.delete(deck)
    await db.commit()
