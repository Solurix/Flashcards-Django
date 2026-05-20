"""MyMemory translation API client.

Free tier: ~5000 words/day anonymous, ~50000/day with a configured email.
See https://mymemory.translated.net/doc/spec.php
"""
from __future__ import annotations

import logging

import httpx

from app.config import get_settings
from app.models.translation import TranslationSource
from app.services.translation_types import TranslationResult

log = logging.getLogger(__name__)

_BASE = "https://api.mymemory.translated.net/get"


class MyMemoryError(RuntimeError):
    pass


class MyMemoryClient:
    """Single-word/short-phrase translator. Returns a TranslationResult or raises."""

    def __init__(
        self,
        *,
        http: httpx.AsyncClient | None = None,
        timeout: float = 8.0,
        email: str | None = None,
    ) -> None:
        self._http = http
        self._owns_http = http is None
        self._timeout = timeout
        self._email = email if email is not None else get_settings().mymemory_email

    async def __aenter__(self) -> MyMemoryClient:
        if self._owns_http:
            self._http = httpx.AsyncClient(timeout=self._timeout)
        return self

    async def __aexit__(self, *_):
        if self._owns_http and self._http is not None:
            await self._http.aclose()
            self._http = None

    async def translate(self, *, source: str, src_lang: str, tgt_lang: str) -> TranslationResult:
        if self._http is None:
            # Auto-context for one-off calls.
            async with self:
                return await self.translate(source=source, src_lang=src_lang, tgt_lang=tgt_lang)

        params: dict[str, str] = {
            "q": source,
            "langpair": f"{src_lang}|{tgt_lang}",
        }
        if self._email:
            params["de"] = self._email

        try:
            resp = await self._http.get(_BASE, params=params)
        except httpx.HTTPError as exc:
            raise MyMemoryError(f"MyMemory request failed: {exc}") from exc

        if resp.status_code != 200:
            raise MyMemoryError(f"MyMemory HTTP {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        response_data = data.get("responseData") or {}
        translated = (response_data.get("translatedText") or "").strip()
        match = response_data.get("match")
        status_code = data.get("responseStatus")

        # responseStatus can be int or string depending on endpoint version.
        if str(status_code) not in {"200", "OK"}:
            details = data.get("responseDetails") or "(no details)"
            raise MyMemoryError(f"MyMemory status {status_code}: {details}")

        if not translated:
            raise MyMemoryError("Empty translation returned")

        try:
            confidence = float(match) if match is not None else None
        except (TypeError, ValueError):
            confidence = None

        return TranslationResult(
            translation=translated,
            source=TranslationSource.free_api,
            provider="mymemory",
            confidence=confidence,
        )
