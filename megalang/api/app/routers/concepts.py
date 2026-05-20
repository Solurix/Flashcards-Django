from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.deps import get_current_user
from app.db import get_db
from app.models.concept import Concept
from app.models.deck import Deck
from app.models.translation import Translation
from app.models.user import User
from app.schemas.concept import (
    ConceptCreate,
    ConceptRead,
    ConceptUpdate,
    TranslationCreate,
    TranslationRead,
    TranslationUpdate,
)

router = APIRouter(prefix="/decks/{deck_id}/concepts", tags=["concepts"])


async def _get_owned_deck(deck_id: uuid.UUID, user: User, db: AsyncSession) -> Deck:
    deck = await db.scalar(select(Deck).where(Deck.id == deck_id))
    if deck is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deck not found")
    if deck.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your deck")
    return deck


async def _get_concept_in_deck(
    deck_id: uuid.UUID, concept_id: uuid.UUID, user: User, db: AsyncSession
) -> Concept:
    await _get_owned_deck(deck_id, user, db)
    concept = await db.scalar(
        select(Concept)
        .where(Concept.id == concept_id, Concept.deck_id == deck_id)
        .options(selectinload(Concept.translations))
    )
    if concept is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concept not found")
    return concept


@router.get("", response_model=list[ConceptRead])
async def list_concepts(
    deck_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Concept]:
    await _get_owned_deck(deck_id, current_user, db)
    result = await db.scalars(
        select(Concept)
        .where(Concept.deck_id == deck_id)
        .options(selectinload(Concept.translations))
        .order_by(Concept.created_at.asc())
    )
    return list(result.all())


@router.post("", response_model=ConceptRead, status_code=status.HTTP_201_CREATED)
async def create_concept(
    deck_id: uuid.UUID,
    body: ConceptCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Concept:
    deck = await _get_owned_deck(deck_id, current_user, db)

    deck_langs = set(deck.languages)
    seen_langs: set[str] = set()
    for t in body.translations:
        code = t.language.lower()
        if code not in deck_langs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Language {code!r} is not in deck languages {sorted(deck_langs)}",
            )
        if code in seen_langs:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate translation for language {code!r}",
            )
        seen_langs.add(code)

    concept = Concept(deck_id=deck.id, notes=body.notes)
    for t in body.translations:
        concept.translations.append(
            Translation(
                language=t.language.lower(),
                word=t.word,
                ipa=t.ipa,
                definition=t.definition,
                synonyms=t.synonyms,
                examples=t.examples,
                source=t.source,
            )
        )

    db.add(concept)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Concept rejected (duplicate translation per language?)",
        ) from exc
    # Re-load with translations eagerly populated for response.
    return await _get_concept_in_deck(deck_id, concept.id, current_user, db)


@router.get("/{concept_id}", response_model=ConceptRead)
async def get_concept(
    deck_id: uuid.UUID,
    concept_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Concept:
    return await _get_concept_in_deck(deck_id, concept_id, current_user, db)


@router.patch("/{concept_id}", response_model=ConceptRead)
async def update_concept(
    deck_id: uuid.UUID,
    concept_id: uuid.UUID,
    body: ConceptUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Concept:
    concept = await _get_concept_in_deck(deck_id, concept_id, current_user, db)
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(concept, k, v)
    await db.commit()
    return await _get_concept_in_deck(deck_id, concept_id, current_user, db)


@router.delete("/{concept_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_concept(
    deck_id: uuid.UUID,
    concept_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    concept = await _get_concept_in_deck(deck_id, concept_id, current_user, db)
    await db.delete(concept)
    await db.commit()


# ----- Translation sub-resource -----


@router.post(
    "/{concept_id}/translations",
    response_model=TranslationRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_translation(
    deck_id: uuid.UUID,
    concept_id: uuid.UUID,
    body: TranslationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Translation:
    deck = await _get_owned_deck(deck_id, current_user, db)
    code = body.language.lower()
    if code not in set(deck.languages):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language {code!r} is not in deck languages",
        )
    # ensure concept exists & belongs to deck
    concept = await db.scalar(
        select(Concept).where(Concept.id == concept_id, Concept.deck_id == deck_id)
    )
    if concept is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concept not found")

    tr = Translation(
        concept_id=concept_id,
        language=code,
        word=body.word,
        ipa=body.ipa,
        definition=body.definition,
        synonyms=body.synonyms,
        examples=body.examples,
        source=body.source,
    )
    db.add(tr)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Translation already exists for language {code!r}",
        ) from exc
    await db.refresh(tr)
    return tr


@router.patch(
    "/{concept_id}/translations/{translation_id}",
    response_model=TranslationRead,
)
async def update_translation(
    deck_id: uuid.UUID,
    concept_id: uuid.UUID,
    translation_id: uuid.UUID,
    body: TranslationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Translation:
    await _get_owned_deck(deck_id, current_user, db)
    tr = await db.scalar(
        select(Translation).where(
            Translation.id == translation_id,
            Translation.concept_id == concept_id,
        )
    )
    if tr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Translation not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(tr, k, v)
    await db.commit()
    await db.refresh(tr)
    return tr


@router.delete(
    "/{concept_id}/translations/{translation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_translation(
    deck_id: uuid.UUID,
    concept_id: uuid.UUID,
    translation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await _get_owned_deck(deck_id, current_user, db)
    tr = await db.scalar(
        select(Translation).where(
            Translation.id == translation_id,
            Translation.concept_id == concept_id,
        )
    )
    if tr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Translation not found")
    await db.delete(tr)
    await db.commit()
