from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
from datetime import datetime
import re

from ..config import settings
from ..models.user import UserRole
from ..utils.security import validate_password_strength


_CONTROL_CHARS_RE = re.compile(r'[\x00-\x1f\x7f-\x9f]')
BCRYPT_MAX_BYTES = 72


def _sanitize_string(value: str, field_name: str, max_length: int = 255) -> str:
    """Strip whitespace, reject control chars, enforce max length."""
    if value is None:
        return value
    value = value.strip()
    if _CONTROL_CHARS_RE.search(value):
        raise ValueError(f"{field_name} contains invalid control characters")
    if len(value) > max_length:
        raise ValueError(f"{field_name} exceeds maximum length of {max_length}")
    return value


def _sanitize_password(value: str) -> str:
    """Validate password without stripping or modifying it.

    Passwords must preserve whitespace and case exactly as entered.
    Only checks: control characters and bcrypt 72-byte limit.
    """
    if value is None:
        return value
    if _CONTROL_CHARS_RE.search(value):
        raise ValueError("Password contains invalid control characters")
    if len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Password exceeds bcrypt limit of {BCRYPT_MAX_BYTES} bytes")
    return value


class UserRegister(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    full_name: Optional[str] = Field(None, max_length=100)
    password: str = Field(..., min_length=8)
    confirm_password: str

    @field_validator("username")
    @classmethod
    def sanitize_username(cls, value: str) -> str:
        return _sanitize_string(value, "username", 50)

    @field_validator("full_name")
    @classmethod
    def sanitize_full_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _sanitize_string(value, "full_name", 100)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        # First check control chars and bcrypt byte limit without stripping
        value = _sanitize_password(value)
        # Then validate password strength
        valid, message = validate_password_strength(value)
        if not valid:
            raise ValueError(message)
        return value

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, value: str, info) -> str:
        password = info.data.get("password")
        if password and value != password:
            raise ValueError("Passwords do not match")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def sanitize_password(cls, value: str) -> str:
        return _sanitize_password(value)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(default=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., max_length=2048)

    @field_validator("refresh_token")
    @classmethod
    def sanitize_refresh_token(cls, value: str) -> str:
        return _sanitize_string(value, "refresh_token", 2048)


class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    full_name: Optional[str] = None
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True
