from __future__ import annotations

import pytest

from app.models.translation import TranslationSource
from app.services.translation_types import TranslationRequest, TranslationResult
from tests.conftest import unique_email


class StubService:
    def __init__(self):
        self.calls: list[TranslationRequest] = []

    async def translate(self, req: TranslationRequest) -> TranslationResult:
        self.calls.append(req)
        return TranslationResult(
            translation=f"<{req.src_lang}->{req.tgt_lang}:{req.source}>",
            ipa="ɪpə",
            source=TranslationSource.ai,
            provider="stub",
        )


@pytest.mark.asyncio
async def test_translate_endpoint_uses_service(client):
    from app.main import app
    from app.routers.translate import get_translation_service

    stub = StubService()
    app.dependency_overrides[get_translation_service] = lambda: stub
    try:
        # need an auth token
        r = await client.post(
            "/api/v1/auth/signup",
            json={"email": unique_email(), "password": "correct-horse-battery-staple"},
        )
        auth = {"Authorization": f"Bearer {r.json()['access_token']}"}

        r = await client.post(
            "/api/v1/translate",
            json={"source": "spoon", "src_lang": "en", "tgt_lang": "es"},
            headers=auth,
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["translation"] == "<en->es:spoon>"
        assert body["provider"] == "stub"
        assert body["source"] == "ai"
        assert len(stub.calls) == 1
    finally:
        app.dependency_overrides.pop(get_translation_service, None)


@pytest.mark.asyncio
async def test_translate_endpoint_requires_auth(client):
    r = await client.post(
        "/api/v1/translate",
        json={"source": "spoon", "src_lang": "en", "tgt_lang": "es"},
    )
    assert r.status_code == 401
