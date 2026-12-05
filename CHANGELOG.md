# Changelog

## [2.2.0] - 2024-12-05

### Added
- Security test suite (test_security.py) with rate limiting, CORS, 404, and token validation tests
- TRUSTED_PROXY environment variable for X-Forwarded-For support behind reverse proxies
- RATE_LIMIT_STORAGE_URI environment variable for Redis-backed rate limiting in multi-worker deployments
- Rate limit violation logging (IP + endpoint only, no sensitive data)
- Production safety: docs/redoc/openapi disabled when ENVIRONMENT=production
- Production safety: error responses never include stack traces in production
- Production safety: root endpoint hides docs links in production
- DEPLOYMENT.md: HTTPS/nginx configuration with X-Forwarded-For headers
- DEPLOYMENT.md: Rate limiting configuration guide for single vs multi-worker
- .env.example: TRUSTED_PROXY and RATE_LIMIT_STORAGE_URI documentation

### Changed
- Password handling: passwords are NO LONGER stripped or modified (preserve whitespace/case)
- Password validation: now checks bcrypt 72-byte limit instead of 128 char limit
- Database initialization: now gracefully handles MongoDB connection failures (for tests/dev)
- Error handler: production mode hides exception details, development mode shows them
- ACCESS_TOKEN_EXPIRE_MINUTES: recommended 30 minutes
- Login error message unified to "Invalid email or password" (prevents user enumeration)
- Frontend login flow simplified (removed user enumeration vulnerability)

### Fixed
- Password sanitization bug: passwords were being stripped of whitespace (now preserved)
- Test suite: MongoDB-dependent tests now skip gracefully when MongoDB unavailable
- Test suite: CORS and 404 tests use client without DB initialization
- Config: allowed_origins_list changed from dynamic attribute to property
- User enumeration vulnerability: login now returns generic error for both cases

### Security
- Passwords preserve exact user input (no stripping/lowercasing)
- Bcrypt 72-byte limit enforced (prevents silent truncation)
- Rate limit violations logged for security monitoring
- Production mode disables API documentation endpoints
- Production mode hides stack traces in error responses
- User isolation verified: all data queries filter by user_id
- Rate limiting on all auth endpoints (login 5/min, signup 3/min, refresh 20/min)
- CORS restricted to explicit methods and headers
- Input sanitization rejects control characters

### Testing
- Added test_security.py with 10 security tests
- 4 tests pass (CORS, 404, production validation)
- 6 tests skip gracefully without MongoDB
- Full test suite run pending (requires MongoDB)

### Dependencies
- Added slowapi==0.1.9 for rate limiting
