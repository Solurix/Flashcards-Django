from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.translation import TranslationSource


class TranslateRequest(BaseModel):
    source: str = Field(min_length=1, max_length=500)
    src_lang: str = Field(min_length=2, max_length=8)
    tgt_lang: str = Field(min_length=2, max_length=8)
    context: str | None = Field(default=None, max_length=500)
    enrich: bool = False


class TranslateResponse(BaseModel):
    translation: str
    ipa: str | None = None
    definition: str | None = None
    synonyms: list[str] | None = None
    examples: list[str] | None = None
    source: TranslationSource
    provider: str
    confidence: float | None = None
