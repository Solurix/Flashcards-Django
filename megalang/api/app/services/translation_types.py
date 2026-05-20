from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.translation import TranslationSource


class TranslationRequest(BaseModel):
    source: str = Field(min_length=1, max_length=500)
    src_lang: str = Field(min_length=2, max_length=8)
    tgt_lang: str = Field(min_length=2, max_length=8)
    # Optional context to disambiguate (e.g. deck topic, sibling words).
    context: str | None = None
    # When true, force the AI provider even if free tier would suffice — used for
    # multi-word phrases or "improve translation" user actions, and for cards where
    # we want enrichment (ipa, definition, examples).
    enrich: bool = False


class TranslationResult(BaseModel):
    translation: str
    ipa: str | None = None
    definition: str | None = None
    synonyms: list[str] | None = None
    examples: list[str] | None = None
    source: TranslationSource
    provider: str  # e.g. "mymemory", "gemini", "cache"
    confidence: float | None = None
