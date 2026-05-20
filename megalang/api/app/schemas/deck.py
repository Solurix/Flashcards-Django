from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_langs(langs: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for lang in langs:
        code = lang.strip().lower()
        if not code:
            continue
        if len(code) > 8:
            raise ValueError(f"Language code too long: {lang!r}")
        if code in seen:
            raise ValueError(f"Duplicate language code: {code!r}")
        seen.add(code)
        out.append(code)
    if not (2 <= len(out) <= 5):
        raise ValueError("Deck must have between 2 and 5 languages")
    return out


class DeckCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    languages: list[str]

    @field_validator("languages")
    @classmethod
    def _check_langs(cls, v: list[str]) -> list[str]:
        return _normalize_langs(v)


class DeckUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    # languages intentionally not updatable here — that's a separate, heavier flow
    # (add/remove language triggers translation generation for all concepts).


class DeckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: str | None
    languages: list[str]
    created_at: datetime
    updated_at: datetime


class DeckWithCounts(DeckRead):
    concept_count: int = 0
