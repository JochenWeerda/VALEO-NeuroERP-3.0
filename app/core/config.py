"""
VALEO-NeuroERP Configuration
Centralized configuration management using Pydantic settings
"""

import json
from typing import Any, List, Optional, Union
from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_database_url() -> str:
    return str(
        PostgresDsn.build(
            scheme="postgresql",
            host="postgres",
            port=5432,
            path="/valeo_neuro_erp",
        )
    )


class Settings(BaseSettings):
    """
    Application settings with environment variable support
    """

    # API Configuration
    API_V1_STR: str = "/api/v1"
    # SC-SECRETS-001: SECRET_KEY MUSS aus Umgebungsvariable geladen werden.
    # Kein hardcoded Default — Startup schlägt fehl wenn nicht gesetzt (außer DEBUG).
    # In Produktion: openssl rand -hex 32 > .env (SECRET_KEY=<value>)
    SECRET_KEY: Optional[str] = None
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days

    # Server Configuration
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    APP_ENV: str = "development"
    DEBUG: bool = False

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_flag(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            normalized = v.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
                return False
        return bool(v)

    # CORS Configuration
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",  # React dev server
        "http://localhost:3001",  # Vite dev server (Fallback)
        "http://localhost:8080",  # Vue dev server
        "http://localhost:5173",  # Vite dev server (Primary)
        "/api/v1/channels/slack/events",
        "/api/v1/channels/teams/events",
    ]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(
        cls, v: Union[str, List[str]]
    ) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # Trusted Hosts
    ALLOWED_HOSTS: List[str] = ["localhost", "127.0.0.1", "testserver"]

    # Database Configuration
    # HINWEIS: In Docker-Umgebung muss host="postgres" sein (Service-Name aus docker-compose.yml)
    # In lokalen Umgebung ohne Docker kann 127.0.0.1 verwendet werden
    DATABASE_URL: str = Field(default_factory=_default_database_url)
    # RLS plan P6: login of valeo_system (BYPASSRLS) for deliberate cross-tenant workers only.
    # Unset: cross-tenant work uses the application login and sees no tenant rows (fail-closed).
    SYSTEM_DATABASE_URL: Optional[str] = None
    DATABASE_CONNECT_ARGS: dict = {}

    # Redis Configuration
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CACHE_TTL: int = 3600  # 1 hour

    # Keycloak Configuration
    KEYCLOAK_URL: str = "http://localhost:8080"
    KEYCLOAK_REALM: str = "valeo-neuro-erp"
    KEYCLOAK_CLIENT_ID: str = "valeo-neuro-erp-backend"
    KEYCLOAK_CLIENT_SECRET: Optional[str] = None
    OIDC_CLIENT_ID: Optional[str] = None
    OIDC_ISSUER_URL: Optional[str] = None
    OIDC_JWKS_URL: Optional[str] = None
    # Mandantenbindung: Traegt das Token einen Mandanten (``tenant_id``/``mandanten_id``), muss die Anfrage
    # denselben nennen — immer. Dieser Schalter verlangt zusaetzlich, dass JEDES Token einen traegt.
    # Erst einschalten, wenn jeder Benutzer im Anmeldedienst das Attribut ``tenant_id`` hat.
    OIDC_TENANT_CLAIM_REQUIRED: bool = False

    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # Security Configuration
    # SC-SECRETS-001: ENCRYPTION_KEY MUSS aus Umgebungsvariable geladen werden.
    ENCRYPTION_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    SECRET_PROVIDER: str = "env"
    REQUIRE_EXTERNAL_SECRETS_IN_PRODUCTION: bool = True
    HASHICORP_VAULT_ADDR: Optional[str] = None
    HASHICORP_VAULT_TOKEN: Optional[str] = None
    HASHICORP_VAULT_MOUNT: str = "secret"
    HASHICORP_VAULT_PATH_PREFIX: str = "valeo-neuroerp"
    OUTBOUND_HTTP_ALLOWED_HOSTS: List[str] = []
    OUTBOUND_HTTP_ALLOWED_DOMAINS: List[str] = []
    SUPERGLUE_ENABLED: bool = False
    SUPERGLUE_BASE_URL: Optional[str] = None
    SUPERGLUE_GRAPHQL_URL: Optional[str] = None
    SUPERGLUE_REST_URL: Optional[str] = None
    SUPERGLUE_DASHBOARD_URL: Optional[str] = None
    SUPERGLUE_AUTH_TOKEN: Optional[str] = None
    SUPERGLUE_TIMEOUT_SECONDS: float = 10.0
    SUPERGLUE_PROVIDER_KEY: str = "superglue"
    SUPERGLUE_ALLOWED_HOSTS: List[str] = []
    SUPERGLUE_ALLOWED_DOMAINS: List[str] = []
    SUPERGLUE_ALLOW_LOOPBACK_DEV_EGRESS: bool = False
    SUPERGLUE_SYNC_ENABLED: bool = False
    SUPERGLUE_EXECUTION_ENABLED: bool = False
    SUPERGLUE_REQUIRE_TENANT_SECRETS: bool = False
    SUPERGLUE_SYNC_STATE_PATH: str = "runtime/superglue/sync-state.json"
    SUPERGLUE_SYNC_HISTORY_PATH: str = "runtime/superglue/sync-history.jsonl"
    SUPERGLUE_QUARANTINE_LOG_PATH: str = "runtime/superglue/quarantine.jsonl"
    SUPERGLUE_EXECUTION_JOURNAL_PATH: str = "runtime/superglue/execution-journal.jsonl"
    SUPERGLUE_ADMIN_STATE_PATH: str = "runtime/superglue/admin-state.json"
    SUPERGLUE_ALERT_ERROR_RATE_PCT: float = 5.0
    SUPERGLUE_ALERT_OPEN_QUARANTINE_COUNT: int = 5
    SUPERGLUE_RUN_RETENTION_DAYS: int = 30
    SUPERGLUE_ARTIFACT_RETENTION_DAYS: int = 14
    AGENT_OPS_STATE_PATH: str = "runtime/agent-ops/state.json"
    AGENT_OPS_HISTORY_PATH: str = "runtime/agent-ops/history.jsonl"
    AGENT_OPS_PLAN_PATH: str = "runtime/agent-ops/planning.json"
    SECURITY_EVENT_PERSISTENCE_ENABLED: bool = True
    SECURITY_EVENT_LOG_PATH: str = "runtime/security-events/security-events.jsonl"

    # Feature Flags
    ENABLE_METRICS: bool = True
    ENABLE_TRACING: bool = False
    ENABLE_CACHE: bool = True

    # OpenTelemetry (Gap 039) — OTLP-HTTP-Endpoint, z.B. http://localhost:4318/v1/traces
    OTEL_EXPORTER_OTLP_ENDPOINT: Optional[str] = None
    OTEL_SERVICE_NAME: str = "valeo-neuroerp-api"

    # Event Bus / Outbox
    EVENT_BUS_ENABLED: bool = False
    EVENT_BUS_PROVIDER: str = "memory"  # memory | nats
    EVENT_BUS_NATS_URL: str = "nats://localhost:4222"
    OUTBOX_WORKER_ENABLED: bool = True
    OUTBOX_WORKER_INTERVAL_SECONDS: int = 5
    # Zeitplaner (app/services/scheduler_service.py): startet in jedem Prozess, ausgefuehrt wird nur im
    # Inhaber der Fuehrungssperre. Aus, solange nicht gesetzt: Tests und Werkzeuge starten keinen Faden.
    SCHEDULER_ENABLED: bool = False

    # Downstream CRM services
    # 127.0.0.1 statt localhost: auf Windows löst httpx localhost zuerst nach ::1
    # auf — kostet ~280 ms pro Cold-Connection (gemessen 328 ms vs. 45 ms).
    CRM_CORE_BASE_URL: str = "http://127.0.0.1:5600"
    CRM_CORE_HTTP_TIMEOUT_SECONDS: float = 5.0
    CRM_SALES_BASE_URL: str = "http://127.0.0.1:5700"
    CRM_SALES_HTTP_TIMEOUT_SECONDS: float = 5.0
    CRM_SERVICE_BASE_URL: str = "http://127.0.0.1:5800"
    CRM_SERVICE_HTTP_TIMEOUT_SECONDS: float = 5.0

    # Multi-tenancy defaults
    DEFAULT_TENANT_ID: str = "00000000-0000-0000-0000-000000000001"
    DEFAULT_BANK_ACCOUNT_ID: str = "1000"  # Kontonummer für OP-Ausgleich (Zahlungseingang)
    DEFAULT_VAT_RATE: float = 0.19  # MwSt-Satz (19 %) für Portal-Shop
    # feeding_advisory ist standardmaessig installiert (heutiges Verhalten);
    # Deaktivierung je Tenant ueber TENANT_MODULE_FLAGS (FEED-REL-047).
    INSTALLED_MODULES: List[str] = ["core", "agrar", "feeding_advisory"]
    TENANT_MODULE_FLAGS: dict[str, list[str]] = {}

    @field_validator("INSTALLED_MODULES", mode="before")
    @classmethod
    def assemble_installed_modules(
        cls, v: Union[str, List[str]]
    ) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    @field_validator("TENANT_MODULE_FLAGS", mode="before")
    @classmethod
    def assemble_tenant_module_flags(
        cls, v: Any
    ) -> dict[str, list[str]]:
        if v is None or v == "":
            return {}
        if isinstance(v, dict):
            return {
                str(tenant_id): [str(module).strip() for module in modules if str(module).strip()]
                for tenant_id, modules in v.items()
                if isinstance(modules, list)
            }
        if isinstance(v, str):
            parsed = json.loads(v)
            if not isinstance(parsed, dict):
                raise ValueError("TENANT_MODULE_FLAGS must be an object")
            return {
                str(tenant_id): [str(module).strip() for module in modules if str(module).strip()]
                for tenant_id, modules in parsed.items()
                if isinstance(modules, list)
            }
        raise ValueError("TENANT_MODULE_FLAGS must be dict or JSON object string")

    @field_validator(
        "OUTBOUND_HTTP_ALLOWED_HOSTS",
        "OUTBOUND_HTTP_ALLOWED_DOMAINS",
        "SUPERGLUE_ALLOWED_HOSTS",
        "SUPERGLUE_ALLOWED_DOMAINS",
        mode="before",
    )
    @classmethod
    def assemble_outbound_allowlists(
        cls, v: Union[str, List[str]]
    ) -> Union[List[str], str]:
        if v is None or v == "":
            return []
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        if isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # External Services
    EMAIL_SMTP_SERVER: Optional[str] = None
    EMAIL_SMTP_PORT: Optional[int] = None
    EMAIL_USERNAME: Optional[str] = None
    EMAIL_PASSWORD: Optional[str] = None
    EMAIL_FROM: Optional[str] = None  # Absender; ohne ihn gilt EMAIL_USERNAME

    # VIES (EU USt-ID-Prüfung) – bei True ruft der Compliance-Worker den VIES-Service auf
    ENABLE_VIES_CHECK: bool = False

    # Agrar Feature-Flags
    AGRAR_ZONEN_FROM_API: bool = False  # True = Zonen via WFS/PostGIS statt Seed-Daten

    # Obsidian Knowledge Vault (RAG-002)
    OBSIDIAN_VAULT_PATH: Optional[str] = None  # z.B. /data/obsidian-vault oder C:\Users\...\vault

    # Rationsoptimierung Microservice
    RATIONS_OPTIMIZATION_URL: Optional[str] = None  # z.B. http://rations-optimization:8000
    # SC-SECRETS-002: In Produktion MUSS dieser Key aus einer Env-Var kommen.
    RATIONS_OPTIMIZATION_API_KEY: Optional[str] = None
    RATIONS_DLG_DATA_PATH: Optional[str] = None  # Pfad zur DLG-FWT-2025-JSON (z.B. /data/DLG_FWT_WK_2025.json)

    # File Storage
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB

    # Pagination
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 1000

    # API Authentication
    # Legacy configuration for isolated compatibility tests; provider auth never accepts it.
    API_DEV_TOKEN: Optional[str] = None
    IDENTITY_SESSION_IDLE_SECONDS: int = Field(default=900, gt=0)
    IDENTITY_SESSION_MAX_SECONDS: int = Field(default=28800, gt=0)
    IDENTITY_REVOCATION_POLL_SECONDS: int = Field(default=5, gt=0)
    IDENTITY_MAX_PARALLEL_JOBS: int = Field(default=3, gt=0)
    IDENTITY_MAX_JOB_SECONDS: int = Field(default=300, gt=0)
    IDENTITY_MAX_JOB_CALLS: int = Field(default=100, gt=0)
    IDENTITY_MAX_JOB_TOKEN_UNITS: int = Field(default=100000, gt=0)
    CHANNEL_SLACK_SIGNING_SECRET: Optional[str] = None
    CHANNEL_SLACK_BOT_TOKEN: Optional[str] = None
    CHANNEL_TEAMS_WEBHOOK_SECRET: Optional[str] = None
    CHANNEL_WHATSAPP_VERIFY_TOKEN: Optional[str] = None
    CHANNEL_INGRESS_MAX_AGE_SECONDS: int = 300
    API_AUTH_EXEMPT_PATHS: List[str] = [
        "/api/v1/health",
        "/api/v1/health/ready",
        "/api/v1/health/live",
        "/api/v1/health/database",
        "/api/v1/channels/slack/events",
        "/api/v1/channels/teams/events",
        "/api/v1/gap/pipeline/status",  # GAP Pipeline Status (für Admin-UI)
        "/api/v1/planung/kalender/ics",  # UIX-063 ICS feed validates token query parameter.
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


# Global settings instance
settings = Settings()
