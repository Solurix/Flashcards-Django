from __future__ import annotations

import pytest

from tests.conftest import unique_email


async def _signup(client) -> tuple[str, dict]:
    email = unique_email()
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "correct-horse-battery-staple"},
    )
    assert r.status_code == 201, r.text
    return email, {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.mark.asyncio
async def test_deck_crud(client):
    _, auth = await _signup(client)

    # list empty
    r = await client.get("/api/v1/decks", headers=auth)
    assert r.status_code == 200
    assert r.json() == []

    # create
    r = await client.post(
        "/api/v1/decks",
        json={
            "name": "Spanish basics",
            "description": "Kitchen vocab",
            "languages": ["EN", "es", "pl"],  # mixed case to verify normalization
        },
        headers=auth,
    )
    assert r.status_code == 201, r.text
    deck = r.json()
    assert deck["name"] == "Spanish basics"
    assert deck["languages"] == ["en", "es", "pl"]
    deck_id = deck["id"]

    # list shows concept_count=0
    r = await client.get("/api/v1/decks", headers=auth)
    assert r.status_code == 200
    decks = r.json()
    assert len(decks) == 1
    assert decks[0]["concept_count"] == 0

    # get one
    r = await client.get(f"/api/v1/decks/{deck_id}", headers=auth)
    assert r.status_code == 200
    assert r.json()["id"] == deck_id

    # patch name
    r = await client.patch(
        f"/api/v1/decks/{deck_id}",
        json={"name": "Spanish kitchen"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Spanish kitchen"

    # delete
    r = await client.delete(f"/api/v1/decks/{deck_id}", headers=auth)
    assert r.status_code == 204

    r = await client.get(f"/api/v1/decks/{deck_id}", headers=auth)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_deck_validation(client):
    _, auth = await _signup(client)

    # too few languages
    r = await client.post(
        "/api/v1/decks",
        json={"name": "x", "languages": ["en"]},
        headers=auth,
    )
    assert r.status_code == 422

    # too many languages
    r = await client.post(
        "/api/v1/decks",
        json={"name": "x", "languages": ["en", "es", "pl", "fr", "de", "ja"]},
        headers=auth,
    )
    assert r.status_code == 422

    # duplicates
    r = await client.post(
        "/api/v1/decks",
        json={"name": "x", "languages": ["en", "EN"]},
        headers=auth,
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_deck_isolation_between_users(client):
    _, auth_a = await _signup(client)
    _, auth_b = await _signup(client)

    r = await client.post(
        "/api/v1/decks",
        json={"name": "A's deck", "languages": ["en", "es"]},
        headers=auth_a,
    )
    deck_id = r.json()["id"]

    # B can't see A's deck in list
    r = await client.get("/api/v1/decks", headers=auth_b)
    assert r.status_code == 200
    assert r.json() == []

    # B can't fetch it directly
    r = await client.get(f"/api/v1/decks/{deck_id}", headers=auth_b)
    assert r.status_code == 403

    # B can't delete it
    r = await client.delete(f"/api/v1/decks/{deck_id}", headers=auth_b)
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_decks_require_auth(client):
    r = await client.get("/api/v1/decks")
    assert r.status_code == 401
