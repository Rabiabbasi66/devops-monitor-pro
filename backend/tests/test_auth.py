import uuid

import pytest


def _unique_user():
    uid = uuid.uuid4().hex[:8]
    return {
        "email": f"user_{uid}@test.com",
        "username": f"user{uid}",
        "full_name": "Test Operator",
        "password": "Password1!",
        "confirm_password": "Password1!",
    }


@pytest.mark.asyncio
async def test_register_and_login(client):
    user = _unique_user()
    reg = await client.post("/api/auth/register", json=user)
    assert reg.status_code == 201

    login = await client.post(
        "/api/auth/login",
        json={"email": user["email"].upper(), "password": user["password"]},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


@pytest.mark.asyncio
async def test_invalid_login_unregistered_account(client):
    response = await client.post(
        "/api/auth/login",
        json={"email": f"nobody_{uuid.uuid4().hex[:6]}@test.com", "password": "wrong"},
    )
    assert response.status_code == 401
    body = response.json()
    assert body["message"] == "Account not registered. Please sign up first"
    assert body["details"]["code"] == "ACCOUNT_NOT_FOUND"


@pytest.mark.asyncio
async def test_login_incorrect_password(client):
    user = _unique_user()
    reg = await client.post("/api/auth/register", json=user)
    assert reg.status_code == 201

    response = await client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": "WrongPassword1!"},
    )
    assert response.status_code == 401
    body = response.json()
    assert body["message"] == "Incorrect password"
    assert body["details"]["code"] == "INCORRECT_PASSWORD"


@pytest.mark.asyncio
async def test_register_weak_password_rejected(client):
    user = _unique_user()
    user["password"] = "weakpass"
    user["confirm_password"] = "weakpass"
    reg = await client.post("/api/auth/register", json=user)
    assert reg.status_code == 422
