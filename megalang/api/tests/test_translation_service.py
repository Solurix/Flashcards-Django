from __future__ import annotations

import pytest

from app.models.translation import TranslationSource
from app.services.gemini import GeminiError
from app.services.mymemory import MyMemoryError
from app.services.translation import TranslationService
from app.services.translation_types import TranslationRequest, TranslationResult


class FakeMyMemory:
    """In-memory MyMemory stub.

    Configure with a dict keyed by (source, src, tgt) -> TranslationResult or exception class.
    """

    def __init__(self, responses: dict):
        self.responses = responses
        self.calls: list[tuple[str, str, str]] = []

    async def translate(self, *, source: str, src_lang: str, tgt_lang: str) -> TranslationResult:
        self.calls.append((source, src_lang, tgt_lang))
        r = self.responses.get((source, src_lang, tgt_lang))
        if isinstance(r, BaseException):
            raise r
        if r is None:
            raise MyMemoryError("no fake response configured")
        return r


class FakeGemini:
    def __init__(self, responses: dict):
        self.responses = responses
        self.calls: list[tuple[str, str, str, str | None]] = []

    async def translate(self, *, source, src_lang, tgt_lang, context=None):
        self.calls.append((source, src_lang, tgt_lang, context))
        r = self.responses.get((source, src_lang, tgt_lang))
        if r is None:
            raise GeminiError("no fake response configured")
        return r

    async def translate_batch(self, pairs):
        out = []
        for source, src_lang, tgt_lang, context in pairs:
            out.append(await self.translate(
                source=source, src_lang=src_lang, tgt_lang=tgt_lang, context=context
            ))
        return out


@pytest.fixture
async def db_session():
    import os

    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    os.environ.setdefault("JWT_SECRET", "test-secret-do-not-use")

    from app import models  # noqa: F401
    from app.db import Base, SessionLocal, engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.mark.asyncio
async def test_passthrough_when_same_language(db_session):
    svc = TranslationService(db_session, mymemory=FakeMyMemory({}), gemini=FakeGemini({}))
    out = await svc.translate(TranslationRequest(source="spoon", src_lang="en", tgt_lang="en"))
    assert out.translation == "spoon"
    assert out.provider == "passthrough"


@pytest.mark.asyncio
async def test_single_word_uses_mymemory_when_confident(db_session):
    mm = FakeMyMemory({
        ("spoon", "en", "es"): TranslationResult(
            translation="cuchara",
            source=TranslationSource.free_api,
            provider="mymemory",
            confidence=0.95,
        )
    })
    gem = FakeGemini({})
    svc = TranslationService(db_session, mymemory=mm, gemini=gem)

    out = await svc.translate(TranslationRequest(source="spoon", src_lang="en", tgt_lang="es"))
    assert out.translation == "cuchara"
    assert out.provider == "mymemory"
    assert mm.calls == [("spoon", "en", "es")]
    assert gem.calls == []


@pytest.mark.asyncio
async def test_falls_back_to_gemini_on_low_confidence(db_session):
    mm = FakeMyMemory({
        ("bat", "en", "es"): TranslationResult(
            translation="bate",
            source=TranslationSource.free_api,
            provider="mymemory",
            confidence=0.4,
        )
    })
    gem = FakeGemini({
        ("bat", "en", "es"): TranslationResult(
            translation="murciélago",
            ipa="muɾˈsjelaɣo",
            definition="mamífero volador nocturno",
            source=TranslationSource.ai,
            provider="gemini",
        )
    })
    svc = TranslationService(db_session, mymemory=mm, gemini=gem)

    out = await svc.translate(
        TranslationRequest(source="bat", src_lang="en", tgt_lang="es", context="nocturnal animal")
    )
    assert out.translation == "murciélago"
    assert out.provider == "gemini"
    assert out.ipa == "muɾˈsjelaɣo"
    assert out.source == TranslationSource.ai


@pytest.mark.asyncio
async def test_multi_word_skips_free_tier(db_session):
    mm = FakeMyMemory({})  # would raise if called
    gem = FakeGemini({
        ("piece of cake", "en", "es"): TranslationResult(
            translation="pan comido",
            source=TranslationSource.ai,
            provider="gemini",
        )
    })
    svc = TranslationService(db_session, mymemory=mm, gemini=gem)

    out = await svc.translate(
        TranslationRequest(source="piece of cake", src_lang="en", tgt_lang="es")
    )
    assert out.translation == "pan comido"
    assert mm.calls == []
    assert gem.calls == [("piece of cake", "en", "es", None)]


@pytest.mark.asyncio
async def test_enrich_true_forces_gemini(db_session):
    mm = FakeMyMemory({})  # would raise
    gem = FakeGemini({
        ("spoon", "en", "es"): TranslationResult(
            translation="cuchara",
            ipa="kuˈtʃaɾa",
            definition="utensilio para sopas",
            source=TranslationSource.ai,
            provider="gemini",
        )
    })
    svc = TranslationService(db_session, mymemory=mm, gemini=gem)
    out = await svc.translate(
        TranslationRequest(source="spoon", src_lang="en", tgt_lang="es", enrich=True)
    )
    assert out.provider == "gemini"
    assert out.ipa is not None
    assert mm.calls == []


@pytest.mark.asyncio
async def test_cache_hits_on_repeat_call(db_session):
    mm = FakeMyMemory({
        ("spoon", "en", "es"): TranslationResult(
            translation="cuchara",
            source=TranslationSource.free_api,
            provider="mymemory",
            confidence=0.95,
        )
    })
    gem = FakeGemini({})
    svc = TranslationService(db_session, mymemory=mm, gemini=gem)

    req = TranslationRequest(source="spoon", src_lang="en", tgt_lang="es")
    first = await svc.translate(req)
    assert first.provider == "mymemory"

    # Second call should not hit MyMemory again.
    second = await svc.translate(req)
    assert second.translation == "cuchara"
    assert second.provider.startswith("cache:")
    assert len(mm.calls) == 1


@pytest.mark.asyncio
async def test_propagates_when_both_providers_fail(db_session):
    mm = FakeMyMemory({("spoon", "en", "es"): MyMemoryError("boom")})
    gem = FakeGemini({})  # no entry -> GeminiError
    svc = TranslationService(db_session, mymemory=mm, gemini=gem)

    with pytest.raises(RuntimeError, match="All translation providers failed"):
        await svc.translate(
            TranslationRequest(source="spoon", src_lang="en", tgt_lang="es")
        )
