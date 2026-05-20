"""Tiered translation service.

Order of resolution:
  1. Cache hit on (source, src_lang, tgt_lang) — return.
  2. If single-word lookup and `enrich=False`: try MyMemory; accept when confidence>0.7.
  3. Otherwise (multi-word, enrich=True, low-confidence free result): Gemini.
  4. Persist whatever provider returned into the cache.
"""
from __future__ import annotations

import hashlib
import logging
import re
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.translation import TranslationSource
from app.models.translation_cache import TranslationCache
from app.services.gemini import GeminiError, GeminiTranslator
from app.services.mymemory import MyMemoryClient, MyMemoryError
from app.services.translation_types import TranslationRequest, TranslationResult

log = logging.getLogger(__name__)

_MIN_FREE_CONFIDENCE = 0.7
_WORD_RX = re.compile(r"^\S+$")


class _MyMemoryLike(Protocol):
    async def translate(
        self, *, source: str, src_lang: str, tgt_lang: str
    ) -> TranslationResult: ...


class _GeminiLike(Protocol):
    async def translate(
        self, *, source: str, src_lang: str, tgt_lang: str, context: str | None = None
    ) -> TranslationResult: ...

    async def translate_batch(
        self, pairs: list[tuple[str, str, str, str | None]]
    ) -> list[TranslationResult]: ...


def _cache_key(source: str, src_lang: str, tgt_lang: str) -> str:
    raw = f"{source.strip().lower()}|{src_lang.lower()}|{tgt_lang.lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _is_single_word(text: str) -> bool:
    return bool(_WORD_RX.fullmatch(text.strip()))


class TranslationService:
    def __init__(
        self,
        db: AsyncSession,
        *,
        mymemory: _MyMemoryLike | None = None,
        gemini: _GeminiLike | None = None,
    ):
        self._db = db
        self._mymemory = mymemory
        self._gemini = gemini

    def _get_mymemory(self) -> _MyMemoryLike:
        if self._mymemory is None:
            self._mymemory = MyMemoryClient()
        return self._mymemory

    def _get_gemini(self) -> _GeminiLike:
        if self._gemini is None:
            self._gemini = GeminiTranslator()
        return self._gemini

    async def _cache_get(self, key: str) -> TranslationResult | None:
        row = await self._db.scalar(select(TranslationCache).where(TranslationCache.hash == key))
        if row is None:
            return None
        payload = dict(row.payload)
        payload.setdefault("provider", row.provider)
        return TranslationResult(**payload)

    async def _cache_put(
        self,
        *,
        key: str,
        source: str,
        src_lang: str,
        tgt_lang: str,
        result: TranslationResult,
    ) -> None:
        payload = result.model_dump(mode="json")
        # On upsert, refresh payload. Dialect-specific because we want
        # `ON CONFLICT DO UPDATE` semantics for idempotency.
        dialect = self._db.bind.dialect.name if self._db.bind else "postgresql"
        if dialect == "postgresql":
            stmt = pg_insert(TranslationCache).values(
                hash=key,
                source=source,
                src_lang=src_lang,
                tgt_lang=tgt_lang,
                payload=payload,
                provider=result.provider,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=["hash"],
                set_={"payload": stmt.excluded.payload, "provider": stmt.excluded.provider},
            )
        else:
            stmt = sqlite_insert(TranslationCache).values(
                hash=key,
                source=source,
                src_lang=src_lang,
                tgt_lang=tgt_lang,
                payload=payload,
                provider=result.provider,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=["hash"],
                set_={"payload": stmt.excluded.payload, "provider": stmt.excluded.provider},
            )
        await self._db.execute(stmt)

    async def translate(self, req: TranslationRequest) -> TranslationResult:
        src = req.source.strip()
        if not src:
            raise ValueError("source is empty")
        src_lang = req.src_lang.lower()
        tgt_lang = req.tgt_lang.lower()
        if src_lang == tgt_lang:
            return TranslationResult(
                translation=src,
                source=TranslationSource.manual,
                provider="passthrough",
            )

        key = _cache_key(src, src_lang, tgt_lang)
        cached = await self._cache_get(key)
        if cached is not None:
            # Mark provider as cache so caller can tell.
            return cached.model_copy(update={"provider": f"cache:{cached.provider}"})

        # Decide path: AI when enriching, multi-word, or after low-confidence free result.
        prefer_ai = req.enrich or not _is_single_word(src)

        result: TranslationResult | None = None
        if not prefer_ai:
            try:
                free = await self._get_mymemory().translate(
                    source=src, src_lang=src_lang, tgt_lang=tgt_lang
                )
                if (free.confidence or 0.0) >= _MIN_FREE_CONFIDENCE:
                    result = free
                else:
                    log.info(
                        "MyMemory low confidence %.2f for %r; falling back to AI",
                        (free.confidence or 0.0),
                        src,
                    )
            except MyMemoryError as exc:
                log.info("MyMemory failed, falling back to AI: %s", exc)

        if result is None:
            try:
                result = await self._get_gemini().translate(
                    source=src,
                    src_lang=src_lang,
                    tgt_lang=tgt_lang,
                    context=req.context,
                )
            except GeminiError as exc:
                raise RuntimeError(
                    f"All translation providers failed for {src!r} ({src_lang}->{tgt_lang}): {exc}"
                ) from exc

        await self._cache_put(
            key=key,
            source=src,
            src_lang=src_lang,
            tgt_lang=tgt_lang,
            result=result,
        )
        await self._db.commit()
        return result
