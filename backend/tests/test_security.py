"""Security tests for rate limiting, CORS, 404, and production validation."""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.rate_limit import limiter as app_limiter


@pytest_asyncio.fixture(autouse=True)
def reset_rate_limiter():
    """Reset the rate limiter before each test to avoid cross-test interference."""
    if hasattr(app_limiter, "_storage"):
        app_limiter._storage.reset()
    yield


@pytest_asyncio.fixture
async def client_no_db():
    """Client without database initialization for tests that don't need DB."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def check_mongodb_available():
    """Check if MongoDB is available without skipping."""
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(("localhost", 27017))
        sock.close()
        return result == 0
    except Exception:
        return False


MONGODB_AVAILABLE = check_mongodb_available()


@pytest.mark.asyncio
async def test_cors_blocked_origin(client_no_db: AsyncClient):
    """Test that requests from non-allowed origins are blocked."""
    response = await client_no_db.get(
        "/health",
        headers={"Origin": "http://evil.example"},
    )
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.asyncio
async def test_cors_allowed_origin(client_no_db: AsyncClient):
    """Test that requests from allowed origins have CORS headers."""
    response = await client_no_db.get(
        "/health",
        headers={"Origin": "http://localhost:8501"},
    )
    assert "access-control-allow-origin" in response.headers


@pytest.mark.asyncio
async def test_404_custom_response(client_no_db: AsyncClient):
    """Test that unknown routes return custom 404 JSON."""
    response = await client_no_db.get("/does-not-exist")
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "path" in data
    assert data["detail"] == "Not found"
    assert data["path"] == "/does-not-exist"


@pytest.mark.asyncio
@pytest.mark.skipif(not MONGODB_AVAILABLE, reason="MongoDB not available")
async def test_login_rate_limit(client_no_db: AsyncClient):
    """Test that login is rate limited to 5/minute."""
    for i in range(5):
        response = await client_no_db.post(
            "/api/auth/login",
            json={"email": "test@example.com", "password": "wrongpassword"},
        )
        assert response.status_code in [200, 401]
    
    response = await client_no_db.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "wrongpassword"},
    )
    assert response.status_code == 429


@pytest.mark.asyncio
@pytest.mark.skipif(not MONGODB_AVAILABLE, reason="MongoDB not available")
async def test_signup_rate_limit(client_no_db: AsyncClient):
    """Test that signup is rate limited to 3/minute."""
    for i in range(3):
        response = await client_no_db.post(
            "/api/auth/register",
            json={
                "email": f"test{i}@example.com",
                "username": f"testuser{i}",
                "password": "TestPass123!",
                "confirm_password": "TestPass123!",
            },
        )
        assert response.status_code in [201, 409]
    
    response = await client_no_db.post(
        "/api/auth/register",
        json={
            "email": "test4@example.com",
            "username": "testuser4",
            "password": "TestPass123!",
            "confirm_password": "TestPass123!",
        },
    )
    assert response.status_code == 429


@pytest.mark.asyncio
@pytest.mark.skipif(not MONGODB_AVAILABLE, reason="MongoDB not available")
async def test_user_enumeration_prevention(client_no_db: AsyncClient):
    """Test that login returns identical response for registered vs unregistered email."""
    # Register a user
    register_resp = await client_no_db.post(
        "/api/auth/register",
        json={
            "email": "registered@example.com",
            "username": "registereduser",
            "password": "TestPass123!",
            "confirm_password": "TestPass123!",
        },
    )
    assert register_resp.status_code == 201
    
    # Try login with registered email + wrong password
    login_registered = await client_no_db.post(
        "/api/auth/login",
        json={"email": "registered@example.com", "password": "wrongpassword"},
    )
    
    # Try login with unregistered email + wrong password
    login_unregistered = await client_no_db.post(
        "/api/auth/login",
        json={"email": "unregistered@example.com", "password": "wrongpassword"},
    )
    
    # Both should return same status code and body
    assert login_registered.status_code == login_unregistered.status_code
    assert login_registered.json() == login_unregistered.json()
    assert login_registered.status_code == 401
    assert "Invalid email or password" in login_registered.json()["detail"]


@pytest.mark.asyncio
@pytest.mark.skipif(not MONGODB_AVAILABLE, reason="MongoDB not available")
async def test_protected_endpoints_no_token(client_no_db: AsyncClient):
    """Test that protected endpoints return 401 without token."""
    endpoints = [
        "/api/servers",
        "/api/alerts",
        "/api/incidents",
        "/api/notifications",
    ]
    
    for endpoint in endpoints:
        response = await client_no_db.get(endpoint)
        assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.skipif(not MONGODB_AVAILABLE, reason="MongoDB not available")
async def test_protected_endpoints_tampered_token(client_no_db: AsyncClient):
    """Test that protected endpoints return 401 with tampered token."""
    tampered_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.invalid"
    
    for endpoint in ["/api/servers", "/api/alerts"]:
        response = await client_no_db.get(
            endpoint,
            headers={"Authorization": f"Bearer {tampered_token}"},
        )
        assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.skipif(not MONGODB_AVAILABLE, reason="MongoDB not available")
async def test_protected_endpoints_expired_token(client_no_db: AsyncClient):
    """Test that protected endpoints return 401 with expired token."""
    from datetime import datetime, timedelta
    from jose import jwt
    from app.utils.security import ALGORITHM
    from app.config import settings
    
    expired_payload = {
        "sub": "testuser",
        "exp": datetime.utcnow() - timedelta(minutes=5),
        "type": "access",
    }
    expired_token = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm=ALGORITHM)
    
    response = await client_no_db.get(
        "/api/servers",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_production_cors_validation():
    """Test that app refuses to start in production with wildcard CORS."""
    import importlib
    import os
    
    original_env = os.environ.copy()
    
    try:
        os.environ["ENVIRONMENT"] = "production"
        os.environ["SECRET_KEY"] = "a" * 32
        os.environ["ALLOWED_ORIGINS"] = "*"
        
        import app.config
        
        with pytest.raises(RuntimeError, match="ALLOWED_ORIGINS"):
            importlib.reload(app.config)
    
    finally:
        os.environ.clear()
        os.environ.update(original_env)
        import app.config
        importlib.reload(app.config)
