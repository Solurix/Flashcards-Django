"""Gemini translation/enrichment client.

Uses the public REST API for `generateContent` with JSON response mode. We keep this
behind a thin interface so tests can substitute a fake without needing the SDK installed.

Pricing/limits guidance (as of 2026-05):
  - gemini-2.0-flash: free tier 15 RPM, 1500 req/day
  - Returns up to 20 translations per call (batched) — see batched prompt below.
"""
from __future__ import annotations

import json
import logging
from typing import Protocol

import httpx

from app.config import get_settings
from app.models.translation import TranslationSource
from app.services.translation_types import TranslationResult

log = logging.getLogger(__name__)

_DEFAULT_MODEL = "gemini-2.0-flash"
_API = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiError(RuntimeError):
    pass


class _GeminiBackend(Protocol):
    async def generate_json(self, *, model: str, prompt: str) -> dict: ...


class HttpGeminiBackend:
    """Real backend that POSTs to the Generative Language REST API."""

    def __init__(self, api_key: str, http: httpx.AsyncClient | None = None, timeout: float = 30.0):
        self._api_key = api_key
        self._http = http
        self._owns_http = http is None
        self._timeout = timeout

    async def __aenter__(self) -> HttpGeminiBackend:
        if self._owns_http:
            self._http = httpx.AsyncClient(timeout=self._timeout)
        return self

    async def __aexit__(self, *_):
        if self._owns_http and self._http is not None:
            await self._http.aclose()
            self._http = None

    async def generate_json(self, *, model: str, prompt: str) -> dict:
        if self._http is None:
            async with self:
                return await self.generate_json(model=model, prompt=prompt)

        url = f"{_API}/{model}:generateContent"
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2,
            },
        }
        try:
            resp = await self._http.post(
                url,
                params={"key": self._api_key},
                json=body,
            )
        except httpx.HTTPError as exc:
            raise GeminiError(f"Gemini request failed: {exc}") from exc

        if resp.status_code != 200:
            raise GeminiError(f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")

        data = resp.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise GeminiError(f"Unexpected Gemini response shape: {data}") from exc
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise GeminiError(f"Gemini returned non-JSON content: {text[:300]}") from exc


def _build_batch_prompt(
    pairs: list[tuple[str, str, str, str | None]],
) -> str:
    """Build the prompt for a batch translation call.

    Each pair is (source, src_lang, tgt_lang, context). Returns a prompt that asks
    Gemini to return a JSON object with a top-level `results` array, each item:
    { translation, ipa, definition, synonyms, examples }.
    """
    items = []
    for i, (source, src_lang, tgt_lang, context) in enumerate(pairs):
        item: dict = {
            "id": i,
            "source": source,
            "src_lang": src_lang,
            "tgt_lang": tgt_lang,
        }
        if context:
            item["context"] = context
        items.append(item)

    schema = (
        "{"
        '"results":[{'
        '"id":int,'
        '"translation":str,'
        '"ipa":str|null,'
        '"definition":str (≤200 chars),'
        '"synonyms":[str]|null,'
        '"examples":[str] (1-2 short example sentences in tgt_lang)'
        "}]"
        "}"
    )

    return (
        "You are a precise multilingual lexicographer. "
        "For each request item, translate `source` (in `src_lang`, ISO 639-1) into `tgt_lang`. "
        "If `context` is given, prefer the sense most consistent with that context. "
        "Provide IPA pronunciation of the translation in the target language. "
        "Provide a short definition in the target language. "
        "Provide 0–3 synonyms in the target language (omit if no good synonyms exist). "
        "Provide 1–2 short example sentences in the target language that demonstrate the word. "
        "Return ONLY valid JSON matching this exact schema (preserve the id from input):\n"
        f"{schema}\n\n"
        f"Request items:\n{json.dumps(items, ensure_ascii=False)}"
    )


class GeminiTranslator:
    """High-level helper that converts batch translation requests into TranslationResults."""

    def __init__(self, backend: _GeminiBackend | None = None, model: str = _DEFAULT_MODEL):
        self._model = model
        self._backend = backend

    async def translate_batch(
        self,
        pairs: list[tuple[str, str, str, str | None]],
    ) -> list[TranslationResult]:
        """Translate up to ~20 pairs in a single Gemini call. Order preserved by `id`."""
        if not pairs:
            return []
        if self._backend is None:
            settings = get_settings()
            if not settings.gemini_api_key:
                raise GeminiError("GEMINI_API_KEY not configured")
            self._backend = HttpGeminiBackend(settings.gemini_api_key)

        prompt = _build_batch_prompt(pairs)
        data = await self._backend.generate_json(model=self._model, prompt=prompt)
        raw_results = data.get("results")
        if not isinstance(raw_results, list):
            raise GeminiError(f"Gemini response missing 'results' array: {data}")

        by_id = {int(r["id"]): r for r in raw_results if "id" in r}
        out: list[TranslationResult] = []
        for i in range(len(pairs)):
            r = by_id.get(i)
            if r is None:
                raise GeminiError(f"Gemini response missing item id={i}")
            translation = (r.get("translation") or "").strip()
            if not translation:
                raise GeminiError(f"Gemini returned empty translation for id={i}")
            synonyms = r.get("synonyms") or None
            if synonyms is not None and not isinstance(synonyms, list):
                synonyms = None
            examples = r.get("examples") or None
            if examples is not None and not isinstance(examples, list):
                examples = None
            out.append(
                TranslationResult(
                    translation=translation,
                    ipa=(r.get("ipa") or None),
                    definition=(r.get("definition") or None),
                    synonyms=synonyms,
                    examples=examples,
                    source=TranslationSource.ai,
                    provider="gemini",
                    confidence=None,
                )
            )
        return out

    async def translate(
        self,
        *,
        source: str,
        src_lang: str,
        tgt_lang: str,
        context: str | None = None,
    ) -> TranslationResult:
        results = await self.translate_batch([(source, src_lang, tgt_lang, context)])
        return results[0]
