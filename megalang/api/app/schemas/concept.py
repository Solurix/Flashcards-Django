from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.translation import TranslationSource


class TranslationCreate(BaseModel):
    language: str = Field(min_length=2, max_length=8)
    word: str = Field(min_length=1, max_length=500)
    ipa: str | None = Field(default=None, max_length=200)
    definition: str | None = Field(default=None, max_length=2000)
    synonyms: list[str] | None = None
    examples: list[str] | None = None
    source: TranslationSource = TranslationSource.manual


class TranslationUpdate(BaseModel):
    word: str | None = Field(default=None, min_length=1, max_length=500)
    ipa: str | None = Field(default=None, max_length=200)
    definition: str | None = Field(default=None, max_length=2000)
    synonyms: list[str] | None = None
    examples: list[str] | None = None
    source: TranslationSource | None = None


class TranslationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    concept_id: uuid.UUID
    language: str
    word: str
    ipa: str | None
    definition: str | None
    synonyms: list[str] | None
    examples: list[str] | None
    audio_url: str | None
    source: TranslationSource
    confidence: float | None
    created_at: datetime
    updated_at: datetime


class ConceptCreate(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)
    # User supplies at least one translation; missing languages will be
    # filled in later by the translation pipeline (Phase 3).
    translations: list[TranslationCreate] = Field(min_length=1)


class ConceptUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)


class ConceptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    deck_id: uuid.UUID
    notes: str | None
    fsrs_state: str
    fsrs_due_at: datetime | None
    last_reviewed_at: datetime | None
    created_at: datetime
    translations: list[TranslationRead]
