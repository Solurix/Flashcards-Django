from __future__ import annotations

import pytest

from tests.conftest import unique_email


@pytest.mark.asyncio
async def test_signup_login_me_refresh_flow(client):
    email = unique_email()
    password = "correct-horse-battery-staple"

    # Signup returns a token pair, 201
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password},
    )
    assert r.status_code == 201, r.text
    pair = r.json()
    assert pair["access_token"] and pair["refresh_token"]
    assert pair["token_type"] == "bearer"

    # Duplicate signup -> 409
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password},
    )
    assert r.status_code == 409

    # Wrong password -> 401
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "nope"},
    )
    assert r.status_code == 401

    # Correct login -> new pair
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert r.status_code == 200
    pair2 = r.json()

    # /me requires bearer token
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401

    r = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {pair2['access_token']}"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == email
    assert "id" in body

    # Refresh with access token should be rejected (wrong type)
    r = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": pair2["access_token"]},
    )
    assert r.status_code == 401

    # Refresh with refresh token works
    r = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": pair2["refresh_token"]},
    )
    assert r.status_code == 200
    pair3 = r.json()
    assert pair3["access_token"] != pair2["access_token"]


@pytest.mark.asyncio
async def test_signup_validation(client):
    # Short password
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": unique_email(), "password": "short"},
    )
    assert r.status_code == 422

    # Invalid email
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": "not-an-email", "password": "longenough-pw"},
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_login_unknown_user(client):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": unique_email(), "password": "whatever-pw"},
    )
    assert r.status_code == 401
