from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SYNTHETIC_DOCS_DIR = DATA_DIR / "synthetic_docs"
UPLOAD_DOCS_DIR = DATA_DIR / "uploads"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_secret_key: str = "ap-guardian-dev-secret-key"
    default_org_id: str = "org-acme-001"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = ""

    # Multimodal Vision
    vlm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    qwen_vl_base_url: str = ""
    qwen_vl_api_key: str = ""
    qwen_vl_model: str = "Qwen/Qwen2.5-VL-7B-Instruct"

    # Hindsight
    hindsight_api_url: str = ""
    hindsight_api_key: str = ""

    # Neo4j
    neo4j_uri: str = ""
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""

    # Email
    email_provider: str = "resend"
    resend_api_key: str = ""
    email_from: str = "ap-guardian@notifications.example.com"
    gmail_access_token: str = ""

    # Twilio Voice
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    twilio_status_callback_url: str = ""

    # MCP
    mcp_transport: str = "stdio"
    mcp_bearer_token: str = "ap-guardian-mcp-local-token"

    @property
    def effective_database_url(self) -> str:
        if self.database_url.strip():
            return self.database_url.strip()
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{(DATA_DIR / 'ap_guardian.db').as_posix()}"

    @property
    def is_postgres(self) -> bool:
        return self.effective_database_url.startswith("postgresql")

    @property
    def cors_origin_list(self) -> List[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    def integration_status(self) -> dict:
        return {
            "database": {
                "mode": "POSTGRESQL" if self.is_postgres else "LOCAL_SQLITE_DEV",
                "connected_live": self.is_postgres,
                "note": "PostgreSQL active" if self.is_postgres else "Set DATABASE_URL for PostgreSQL; using local SQLite dev DB",
            },
            "vlm": {
                "provider": self.vlm_provider,
                "model": self.gemini_model if self.vlm_provider == "gemini" else self.qwen_vl_model,
                "connected_live": bool(
                    (self.vlm_provider == "gemini" and self.gemini_api_key)
                    or (self.vlm_provider == "qwen_vl" and self.qwen_vl_base_url)
                ),
                "note": "Live VLM + Docling/OCR" if self.gemini_api_key or self.qwen_vl_base_url else "Docling + PyMuPDF + RapidOCR local extraction active (set GEMINI_API_KEY for VLM)",
            },
            "hindsight": {
                "mode": "HINDSIGHT_API" if self.hindsight_api_url else "HINDSIGHT_LOCAL_MIRROR",
                "connected_live": bool(self.hindsight_api_url),
                "url": self.hindsight_api_url or "local://hindsight-mirror",
                "note": "Connected to Hindsight API" if self.hindsight_api_url else "Set HINDSIGHT_API_URL (+ HINDSIGHT_API_KEY) for Hindsight server/cloud; local mirror active",
            },
            "neo4j": {
                "mode": "NEO4J_LIVE" if self.neo4j_uri else "NETWORKX_LOCAL_GRAPH",
                "connected_live": bool(self.neo4j_uri),
                "note": "Connected to Neo4j" if self.neo4j_uri else "Set NEO4J_URI for Neo4j; schema-identical NetworkX graph active",
            },
            "email": {
                "provider": self.email_provider,
                "connected_live": bool(self.resend_api_key or self.gmail_access_token),
                "note": "Live email delivery ready" if (self.resend_api_key or self.gmail_access_token) else "Outbox demo adapter active (set RESEND_API_KEY or GMAIL_ACCESS_TOKEN for live send)",
            },
            "twilio_voice": {
                "mode": "TWILIO_LIVE" if (self.twilio_account_sid and self.twilio_auth_token) else "SIMULATED_MODE",
                "connected_live": bool(self.twilio_account_sid and self.twilio_auth_token),
                "note": "Live Twilio Voice ready" if (self.twilio_account_sid and self.twilio_auth_token) else "Simulated voice verification active (set TWILIO_* credentials for live calls)",
            },
            "mcp_erp": {
                "mode": "FASTMCP_OFFICIAL_SDK",
                "connected_live": True,
                "transport": self.mcp_transport,
                "note": "Official Python MCP SDK FastMCP server active",
            },
        }


settings = Settings()
