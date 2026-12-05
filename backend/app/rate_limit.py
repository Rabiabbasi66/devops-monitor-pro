from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from .config import settings
import logging

logger = logging.getLogger("devops_monitor")


def get_client_ip(request) -> str:
    """Get client IP, respecting TRUSTED_PROXY setting."""
    if settings.TRUSTED_PROXY:
        # Trust X-Forwarded-For header (first entry is original client)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    # Fall back to direct remote address
    return get_remote_address(request)


def on_rate_limit_exceeded(request, exc: RateLimitExceeded):
    """Log rate limit violations (IP + endpoint, never password/email)."""
    client_ip = get_client_ip(request)
    endpoint = request.url.path
    logger.warning(f"Rate limit exceeded: IP={client_ip}, endpoint={endpoint}")


# Rate limiter keyed by client IP
# Uses in-memory storage by default; set RATE_LIMIT_STORAGE_URI=redis://... for production
limiter = Limiter(key_func=get_client_ip, storage_uri=settings.RATE_LIMIT_STORAGE_URI)
limiter._on_rate_limit_exceeded = on_rate_limit_exceeded
