"""Auth configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class AuthConfig:
    """Configuration for JWT validation.

    All values are read from environment variables. Without configuration the
    service fails closed: DEV_MODE is off and a token without a verifiable
    signature (no OIDC_JWKS_URI) is rejected. Local development switches the
    bypass on explicitly with AUTH_DEV_MODE=true.
    """

    # OIDC / JWT
    OIDC_ISSUER: str = os.getenv("OIDC_ISSUER", "")
    OIDC_JWKS_URI: str = os.getenv("OIDC_JWKS_URI", "")
    OIDC_AUDIENCE: str = os.getenv("OIDC_AUDIENCE", "valeo-neuro-erp")
    JWT_ALGORITHMS: List[str] = field(
        default_factory=lambda: os.getenv("JWT_ALGORITHMS", "RS256").split(",")
    )

    # Dev mode – NEVER enable in production! Off unless set explicitly: an unset
    # variable used to switch token checks off (31.12.2026).
    DEV_MODE: bool = os.getenv("AUTH_DEV_MODE", "false").lower() in ("true", "1", "yes")
    DEV_USER_ID: str = os.getenv("AUTH_DEV_USER_ID", "dev-user")
    DEV_TENANT_ID: str = os.getenv("AUTH_DEV_TENANT_ID", "default")
    DEV_ROLES: List[str] = field(
        default_factory=lambda: os.getenv("AUTH_DEV_ROLES", "admin").split(",")
    )

    # Public paths that never require auth
    PUBLIC_PATHS: List[str] = field(
        default_factory=lambda: [
            "/health",
            "/ready",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/api/openapi.json",
            "/metrics",
        ]
    )

    # Rate limiting
    RATE_LIMIT_ENABLED: bool = os.getenv("RATE_LIMIT_ENABLED", "false").lower() in ("true", "1")
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))

