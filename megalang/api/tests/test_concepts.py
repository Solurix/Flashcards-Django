from __future__ import annotations

import pytest

from tests.conftest import unique_email


async def _signup_and_deck(client, languages=None):
    languages = languages or ["en", "es", "pl"]
    email = unique_email()
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "correct-horse-battery-staple"},
    )
    auth = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = await client.post(
        "/api/v1/decks",
        json={"name": "deck", "languages": languages},
        headers=auth,
    )
    return auth, r.json()["id"]


@pytest.mark.asyncio
async def test_concept_create_and_get(client):
    auth, deck_id = await _signup_and_deck(client)

    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts",
        json={
            "notes": "kitchen item",
            "translations": [
                {"language": "en", "word": "spoon"},
                {"language": "es", "word": "cuchara", "ipa": "kuˈtʃaɾa"},
            ],
        },
        headers=auth,
    )
    assert r.status_code == 201, r.text
    concept = r.json()
    assert len(concept["translations"]) == 2
    assert concept["fsrs_state"] == "new"
    cid = concept["id"]

    # list
    r = await client.get(f"/api/v1/decks/{deck_id}/concepts", headers=auth)
    assert r.status_code == 200
    assert len(r.json()) == 1

    # get one
    r = await client.get(f"/api/v1/decks/{deck_id}/concepts/{cid}", headers=auth)
    assert r.status_code == 200
    assert {t["language"] for t in r.json()["translations"]} == {"en", "es"}


@pytest.mark.asyncio
async def test_concept_rejects_language_not_in_deck(client):
    auth, deck_id = await _signup_and_deck(client, languages=["en", "es"])

    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts",
        json={
            "translations": [
                {"language": "en", "word": "spoon"},
                {"language": "ja", "word": "スプーン"},  # ja not in deck
            ]
        },
        headers=auth,
    )
    assert r.status_code == 400
    assert "ja" in r.json()["detail"]


@pytest.mark.asyncio
async def test_concept_rejects_duplicate_language_in_payload(client):
    auth, deck_id = await _signup_and_deck(client)

    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts",
        json={
            "translations": [
                {"language": "en", "word": "spoon"},
                {"language": "en", "word": "fork"},
            ]
        },
        headers=auth,
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_translation_subresource_crud(client):
    auth, deck_id = await _signup_and_deck(client)

    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts",
        json={"translations": [{"language": "en", "word": "spoon"}]},
        headers=auth,
    )
    cid = r.json()["id"]

    # add another language
    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts/{cid}/translations",
        json={"language": "es", "word": "cuchara"},
        headers=auth,
    )
    assert r.status_code == 201
    tid = r.json()["id"]

    # duplicate language conflicts
    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts/{cid}/translations",
        json={"language": "es", "word": "duplicada"},
        headers=auth,
    )
    assert r.status_code == 409

    # patch
    r = await client.patch(
        f"/api/v1/decks/{deck_id}/concepts/{cid}/translations/{tid}",
        json={"definition": "utensil for soups"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["definition"] == "utensil for soups"

    # delete
    r = await client.delete(
        f"/api/v1/decks/{deck_id}/concepts/{cid}/translations/{tid}",
        headers=auth,
    )
    assert r.status_code == 204


@pytest.mark.asyncio
async def test_concept_isolation_between_users(client):
    auth_a, deck_id = await _signup_and_deck(client)

    # User B
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": unique_email(), "password": "correct-horse-battery-staple"},
    )
    auth_b = {"Authorization": f"Bearer {r.json()['access_token']}"}

    r = await client.post(
        f"/api/v1/decks/{deck_id}/concepts",
        json={"translations": [{"language": "en", "word": "spoon"}]},
        headers=auth_b,
    )
    assert r.status_code == 403
