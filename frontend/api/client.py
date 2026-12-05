"""Hardened REST API client and authentication helpers for DevOps Monitor Pro."""

from dataclasses import dataclass
import hashlib
import re
from typing import Any, Dict, Optional, Tuple

import requests
import streamlit as st

from config import API_URL

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_CLEAN_REGEX = re.compile(r"[^a-zA-Z0-9_]")


@dataclass
class AuthResult:
    """Structured outcome for login and registration calls."""

    ok: bool
    code: str = ""
    message: str = ""
    user: Optional[Dict[str, Any]] = None


class _ErrorResponse:
    """Returned when a request exception occurs so callers get a consistent interface."""

    def __init__(self, error: str):
        self.status_code = 0
        self.text = error

    def json(self) -> Dict[str, Any]:
        return {}


def validate_email_input(email: str) -> Tuple[bool, str]:
    """Validate email syntax before calling the backend."""
    cleaned = (email or "").strip()
    if not cleaned:
        return False, "Email address is required."
    if len(cleaned) > 254 or not EMAIL_REGEX.match(cleaned):
        return False, "Please enter a valid email address."
    return True, ""


def evaluate_password_strength(password: str) -> Dict[str, Any]:
    """Return password strength score (0-5), label, and rule checks."""
    checks = {
        "min_length": len(password) >= 8,
        "uppercase": any(c.isupper() for c in password),
        "lowercase": any(c.islower() for c in password),
        "digit": any(c.isdigit() for c in password),
        "special": bool(re.search(r'[!@#$%^&*(),.?":{}|<>_\-+=]', password)),
        "max_bytes": len(password.encode("utf-8")) <= 72,
    }
    score = sum(
        1
        for key in ("min_length", "uppercase", "lowercase", "digit", "special")
        if checks[key]
    )
    if not checks["max_bytes"]:
        label = "Too Long (max 72 bytes)"
    elif score <= 2:
        label = "Weak"
    elif score == 3:
        label = "Fair"
    elif score == 4:
        label = "Good"
    else:
        label = "Strong"

    passed = all(checks.values())
    return {"score": score, "label": label, "checks": checks, "passed": passed}


def derive_username(name: str, email: str) -> str:
    """Derive a backend-compatible alphanumeric/underscore username (3-50 chars)."""
    base = USERNAME_CLEAN_REGEX.sub("_", (name or "").strip().lower()).strip("_")
    if len(base) < 3:
        local_part = (email or "operator").split("@")[0]
        base = USERNAME_CLEAN_REGEX.sub("_", local_part.lower()).strip("_")
    if len(base) < 3:
        base = f"user_{hashlib.sha256((email or 'op').encode()).hexdigest()[:6]}"
    return base[:50]


def _extract_error(response: requests.Response) -> Tuple[str, str]:
    """Safely extract sanitized error message and machine code from API response."""
    try:
        payload = response.json()
    except ValueError:
        return "", ""

    if not isinstance(payload, dict):
        return "", ""

    message = payload.get("message") or payload.get("detail") or ""
    if isinstance(message, list):
        # FastAPI/Pydantic validation error list
        parts = [str(item.get("msg", "")) for item in message if isinstance(item, dict)]
        message = "; ".join(p for p in parts if p)
    elif not isinstance(message, str):
        message = str(message)

    details = payload.get("details")
    code = ""
    if isinstance(details, dict):
        code = str(details.get("code", ""))
        if not message and isinstance(details.get("errors"), list) and details["errors"]:
            first_err = details["errors"][0]
            if isinstance(first_err, dict):
                message = str(first_err.get("msg", "Validation failed")).replace("Value error, ", "")

    return message.strip(), code


class APIClient:
    """REST client with structured auth handling and automatic JWT refresh."""

    def _headers(self) -> Dict[str, str]:
        token = st.session_state.get("token")
        return {"Authorization": f"Bearer {token}"} if token else {}

    def token_fingerprint(self) -> str:
        """Short non-reversible hash of the current JWT for cache partitioning."""
        token = st.session_state.get("token") or ""
        if not token:
            return "anon"
        return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]

    def clear_session(self) -> None:
        """Reset authentication state cleanly on logout or expired session."""
        for key in ("token", "refresh_token", "user", "selected_server", "auth_prefill_email"):
            if key in st.session_state:
                st.session_state[key] = None
        st.session_state["cache_nonce"] = st.session_state.get("cache_nonce", 0) + 1

    def _try_refresh_token(self) -> bool:
        """Attempt to exchange refresh_token for a new JWT pair once."""
        refresh_token = st.session_state.get("refresh_token")
        if not refresh_token:
            return False
        try:
            resp = requests.post(
                f"{API_URL}/auth/refresh",
                json={"refresh_token": refresh_token},
                timeout=12,
            )
        except requests.exceptions.RequestException:
            return False

        if resp.status_code == 200:
            data = resp.json()
            st.session_state.token = data.get("access_token")
            if data.get("refresh_token"):
                st.session_state.refresh_token = data["refresh_token"]
            return bool(st.session_state.token)
        return False

    def _request(self, method: str, path: str, **kwargs):
        """Send an HTTP request with transparent 401 token refresh."""
        kwargs.setdefault("timeout", 15)
        try:
            response = requests.request(
                method, f"{API_URL}{path}", headers=self._headers(), **kwargs
            )
        except requests.exceptions.RequestException as exc:
            return _ErrorResponse(str(exc))

        if response.status_code == 401 and st.session_state.get("refresh_token"):
            if self._try_refresh_token():
                try:
                    response = requests.request(
                        method, f"{API_URL}{path}", headers=self._headers(), **kwargs
                    )
                except requests.exceptions.RequestException as exc:
                    return _ErrorResponse(str(exc))
            else:
                self.clear_session()
        return response

    def login(self, email: str, password: str) -> AuthResult:
        """Authenticate a user and distinguish unregistered accounts vs wrong passwords."""
        valid_email, email_err = validate_email_input(email)
        if not valid_email:
            return AuthResult(ok=False, code="VALIDATION_ERROR", message=email_err)
        if not password:
            return AuthResult(ok=False, code="VALIDATION_ERROR", message="Password is required.")

        normalized_email = email.strip().lower()
        try:
            response = requests.post(
                f"{API_URL}/auth/login",
                json={"email": normalized_email, "password": password},
                timeout=15,
            )
        except requests.exceptions.RequestException:
            return AuthResult(
                ok=False,
                code="CONNECTION_ERROR",
                message="Unable to reach authentication service. Please try again shortly.",
            )

        if response.status_code == 200:
            data = response.json()
            st.session_state.token = data["access_token"]
            st.session_state.refresh_token = data.get("refresh_token")
            st.session_state.cache_nonce = st.session_state.get("cache_nonce", 0) + 1
            self.get_user_details()
            return AuthResult(
                ok=True,
                code="OK",
                message="Authenticated",
                user=st.session_state.get("user"),
            )

        # Handle rate limiting
        if response.status_code == 429:
            return AuthResult(
                ok=False,
                code="RATE_LIMITED",
                message="Too many login attempts. Please wait a minute and try again.",
            )

        msg, code = _extract_error(response)
        msg_lower = msg.lower()

        # SECURITY: Backend now returns generic "Invalid email or password" for both cases
        # to prevent user enumeration. We treat all 401s the same.
        if response.status_code == 401 or "invalid email or password" in msg_lower:
            return AuthResult(
                ok=False,
                code="INVALID_CREDENTIALS",
                message="Invalid email or password",
            )

        if response.status_code == 403:
            return AuthResult(
                ok=False,
                code="INACTIVE_ACCOUNT",
                message="This account is currently inactive.",
            )

        if response.status_code == 422:
            return AuthResult(
                ok=False,
                code="VALIDATION_ERROR",
                message="Please enter a valid email address and password.",
            )

        return AuthResult(
            ok=False,
            code="AUTH_FAILED",
            message=msg or "Authentication failed. Please verify your credentials.",
        )

    def register(
        self,
        name: str,
        email: str,
        password: str,
        confirm_password: str,
        username: Optional[str] = None,
    ) -> AuthResult:
        """Create a new user account with input and password-strength validation."""
        cleaned_name = (name or "").strip()
        if len(cleaned_name) < 2:
            return AuthResult(
                ok=False,
                code="VALIDATION_ERROR",
                message="Please enter your full name (at least 2 characters).",
            )

        valid_email, email_err = validate_email_input(email)
        if not valid_email:
            return AuthResult(ok=False, code="VALIDATION_ERROR", message=email_err)

        strength = evaluate_password_strength(password)
        if not strength["passed"]:
            return AuthResult(
                ok=False,
                code="WEAK_PASSWORD",
                message="Password must be 8+ chars with uppercase, lowercase, number, and symbol.",
            )

        if password != confirm_password:
            return AuthResult(
                ok=False,
                code="PASSWORD_MISMATCH",
                message="Passwords do not match.",
            )

        normalized_email = email.strip().lower()
        resolved_username = (username or "").strip() or derive_username(cleaned_name, normalized_email)
        if not re.match(r"^[a-zA-Z0-9_]{3,50}$", resolved_username):
            return AuthResult(
                ok=False,
                code="VALIDATION_ERROR",
                message="Username must be 3-50 characters (letters, numbers, underscores).",
            )

        try:
            response = requests.post(
                f"{API_URL}/auth/register",
                json={
                    "email": normalized_email,
                    "username": resolved_username,
                    "full_name": cleaned_name,
                    "password": password,
                    "confirm_password": confirm_password,
                },
                timeout=15,
            )
        except requests.exceptions.RequestException:
            return AuthResult(
                ok=False,
                code="CONNECTION_ERROR",
                message="Unable to reach registration service. Please try again shortly.",
            )

        if response.status_code == 201:
            return AuthResult(
                ok=True,
                code="CREATED",
                message="Account created successfully! Please sign in.",
            )

        msg, _ = _extract_error(response)
        if response.status_code == 409:
            return AuthResult(
                ok=False,
                code="CONFLICT",
                message=msg or "An account with this email or username already exists.",
            )
        return AuthResult(
            ok=False,
            code="REGISTER_FAILED",
            message=msg or "Registration failed. Please check your inputs.",
        )

    def get_user_details(self):
        """Fetch current user's profile from GET {API_URL}/auth/me and store in session."""
        response = self._request("GET", "/auth/me")
        if response.status_code == 200:
            st.session_state.user = response.json()
        return response

    def get(self, path: str, **params):
        return self._request("GET", path, params=params)

    def post(self, path: str, json: Optional[Dict[str, Any]] = None):
        return self._request("POST", path, json=json)

    def put(self, path: str, json: Optional[Dict[str, Any]] = None):
        return self._request("PUT", path, json=json)

    def delete(self, path: str):
        return self._request("DELETE", path)
