"""Application configuration settings."""

import os
from functools import lru_cache
from typing import Callable

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def create_range_validator(min_val: int, max_val: int, field_name: str) -> Callable:
    """Create a field validator that checks if a value is within a range.

    Args:
        min_val: Minimum allowed value (inclusive)
        max_val: Maximum allowed value (inclusive)
        field_name: Name of the field being validated (for error messages)

    Returns:
        Validator function
    """
    @classmethod
    def validator(cls, v: int) -> int:
        if v < min_val or v > max_val:
            raise ValueError(f"{field_name} must be between {min_val} and {max_val}")
        return v
    return validator


class Settings(BaseSettings):
    """Central application settings loaded from environment variables."""

    app_name: str = "LLM Agent Template Backend"
    environment: str = "development"
    openai_api_key: SecretStr | None = None
    langsmith_api_key: SecretStr | None = None

    # Observability Configuration (S6)
    langsmith_tracing_enabled: bool = False
    langsmith_project_name: str = "llm-agent-template"
    langsmith_sampling_rate: float = 1.0
    langsmith_sampling_strategy: str = "always"
    langsmith_include_inputs: bool = True
    langsmith_include_outputs: bool = True

    # Database Configuration
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "postgres"
    db_password: str = "postgres"
    db_name: str = "agent"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/agent"

    # LLM Provider Configuration
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.7
    llm_timeout: int = 30
    llm_max_retries: int = 3
    llm_max_tokens: int | None = None

    # Memory Configuration
    memory_max_tokens: int = 4000
    memory_max_turns: int = 10
    memory_enable_summarization: bool = True

    @field_validator("database_url", mode="before")
    @classmethod
    def build_database_url(cls, v: str | None, info) -> str:
        """Build database URL from individual components if not explicitly set via environment.

        This validator only runs during Settings initialization, not on every access.
        The os import is at module level for efficiency.
        """
        # If DATABASE_URL is explicitly set via environment, use it as-is
        if "DATABASE_URL" in os.environ:
            return v if v else "postgresql+asyncpg://postgres:postgres@localhost:5432/agent"

        # Otherwise, build from individual components
        db_user = info.data.get("db_user", "postgres")
        db_password = info.data.get("db_password", "postgres")
        db_host = info.data.get("db_host", "localhost")
        db_port = info.data.get("db_port", 5432)
        db_name = info.data.get("db_name", "agent")

        return f"postgresql+asyncpg://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

    validate_memory_max_tokens = field_validator("memory_max_tokens")(
        create_range_validator(1, 128000, "memory_max_tokens")
    )

    validate_memory_max_turns = field_validator("memory_max_turns")(
        create_range_validator(1, 1000, "memory_max_turns")
    )

    # RAG Configuration
    rag_enabled: bool = True
    rag_embedding_model: str = "text-embedding-ada-002"
    rag_embedding_dimension: int = 1536
    rag_chunk_size: int = 512
    rag_chunk_overlap: int = 50
    rag_top_k: int = 5
    rag_mmr_diversity: float = 0.3
    rag_min_similarity: float = 0.0

    # Tools Configuration
    tools_enabled: bool = True
    tools_max_iterations: int = 3  # Maximum number of tool execution iterations
    web_search_enabled: bool = True
    web_search_provider: str = "duckduckgo"  # 'duckduckgo' or 'serpapi'
    web_search_api_key: SecretStr | None = None  # Required for serpapi
    web_search_timeout: int = 10  # seconds
    web_search_max_results: int = 5
    web_search_rate_limit: int = 10  # requests per minute
    web_search_blocked_domains: str = ""  # Comma-separated list of domains to block

    validate_rag_chunk_size = field_validator("rag_chunk_size")(
        create_range_validator(1, 2048, "rag_chunk_size")
    )

    validate_rag_chunk_overlap = field_validator("rag_chunk_overlap")(
        create_range_validator(0, 512, "rag_chunk_overlap")
    )

    validate_rag_top_k = field_validator("rag_top_k")(
        create_range_validator(1, 50, "rag_top_k")
    )

    @field_validator("rag_mmr_diversity")
    @classmethod
    def validate_mmr_diversity(cls, v: float) -> float:
        """Validate MMR diversity parameter is between 0 and 1."""
        if v < 0.0 or v > 1.0:
            raise ValueError("rag_mmr_diversity must be between 0.0 and 1.0")
        return v

    validate_tools_max_iterations = field_validator("tools_max_iterations")(
        create_range_validator(1, 10, "tools_max_iterations")
    )

    @field_validator("web_search_provider")
    @classmethod
    def validate_web_search_provider(cls, v: str) -> str:
        """Validate web search provider is supported."""
        allowed = ["duckduckgo", "serpapi"]
        if v not in allowed:
            raise ValueError(f"web_search_provider must be one of {allowed}")
        return v

    @field_validator("web_search_api_key")
    @classmethod
    def validate_web_search_api_key(cls, v: SecretStr | None, info) -> SecretStr | None:
        """Validate that SerpAPI key is set when provider is serpapi."""
        web_search_provider = info.data.get("web_search_provider", "duckduckgo")
        web_search_enabled = info.data.get("web_search_enabled", True)
        if web_search_enabled and web_search_provider == "serpapi" and v is None:
            raise ValueError("web_search_api_key is required when web_search_provider is 'serpapi'")
        return v

    validate_web_search_timeout = field_validator("web_search_timeout")(
        create_range_validator(1, 60, "web_search_timeout")
    )

    validate_web_search_max_results = field_validator("web_search_max_results")(
        create_range_validator(1, 10, "web_search_max_results")
    )

    validate_web_search_rate_limit = field_validator("web_search_rate_limit")(
        create_range_validator(1, 100, "web_search_rate_limit")
    )

    @property
    def parsed_web_search_blocked_domains(self) -> list[str]:
        """Parse blocked domains from comma-separated string.

        Validates domain format (basic validation for valid domain characters).
        Malformed domains are skipped with a warning.
        """
        import re
        import logging

        if not self.web_search_blocked_domains or self.web_search_blocked_domains.strip() == "":
            return []

        logger = logging.getLogger(__name__)
        validated_domains = []
        # Basic domain pattern: alphanumeric, hyphens, dots
        domain_pattern = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9-]*(\.[a-zA-Z0-9][a-zA-Z0-9-]*)*\.[a-zA-Z]{2,}$|^[a-zA-Z0-9][a-zA-Z0-9-]*(\.[a-zA-Z0-9][a-zA-Z0-9-]*)+$')

        for domain in self.web_search_blocked_domains.split(","):
            domain = domain.strip()
            if not domain:
                continue

            # Validate domain format
            if not domain_pattern.match(domain):
                logger.warning("Skipping invalid blocked domain format: %s", domain)
                continue

            validated_domains.append(domain)

        return validated_domains

    # CORS settings
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    cors_allow_methods: list[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    cors_allow_headers: list[str] = ["Content-Type", "Authorization"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        """Parse CORS origins from comma-separated string or list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("cors_allow_methods", mode="before")
    @classmethod
    def parse_cors_methods(cls, v: str | list[str]) -> list[str]:
        """Parse CORS methods from comma-separated string or list."""
        if isinstance(v, str):
            return [method.strip() for method in v.split(",") if method.strip()]
        return v

    @field_validator("cors_allow_headers", mode="before")
    @classmethod
    def parse_cors_headers(cls, v: str | list[str]) -> list[str]:
        """Parse CORS headers from comma-separated string or list."""
        if isinstance(v, str):
            return [header.strip() for header in v.split(",") if header.strip()]
        return v

    # Rate limiting settings
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 10
    rate_limit_period: int = 60  # seconds

    # Security Configuration (S8)
    security_pii_redaction_enabled: bool = True
    security_redact_emails: bool = True
    security_redact_phones: bool = True
    security_redact_ssn: bool = True
    security_redact_credit_cards: bool = True
    security_redact_api_keys: bool = True
    security_redact_ip_addresses: bool = False
    security_redact_addresses: bool = False

    # Row-Level Security (RLS) Configuration
    security_rls_enabled: bool = Field(
        default=False,
        description="Enable RLS enforcement (requires migration: alembic upgrade head)"
    )
    security_rls_strict_mode: bool = Field(
        default=False,
        description="Require user_id for ALL operations, reject requests without RLS context"
    )

    @field_validator("security_rls_strict_mode")
    @classmethod
    def validate_rls_strict_mode(cls, v: bool, info) -> bool:
        """Validate RLS strict mode requires RLS to be enabled."""
        # Access other field values through info.data
        if v and not info.data.get("security_rls_enabled", False):
            raise ValueError("Cannot enable RLS strict mode without enabling RLS (security_rls_enabled=true)")
        return v

    # Input moderation settings
    security_moderation_enabled: bool = True
    security_moderation_check_injection: bool = True
    security_moderation_check_length: bool = True
    security_moderation_max_content_length: int = 50000
    security_moderation_strict_mode: bool = False
    security_moderation_blocked_strings: str = ""  # Comma-separated list

    validate_security_moderation_max_content_length = field_validator("security_moderation_max_content_length")(
        create_range_validator(1, 1000000, "security_moderation_max_content_length")
    )

    @property
    def parsed_moderation_blocked_strings(self) -> list[str]:
        """Parse blocked strings from comma-separated string.

        Returns:
            List of blocked strings, trimmed and filtered for empty values
        """
        if not self.security_moderation_blocked_strings or self.security_moderation_blocked_strings.strip() == "":
            return []

        return [
            s.strip()
            for s in self.security_moderation_blocked_strings.split(",")
            if s.strip()
        ]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("openai_api_key")
    @classmethod
    def validate_openai_key(cls, v: SecretStr | None, info) -> SecretStr | None:
        """Validate that OpenAI API key is set in production environments."""
        if info.data.get("environment") == "production" and v is None:
            raise ValueError("openai_api_key is required in production environment")
        return v

    @field_validator("langsmith_sampling_rate")
    @classmethod
    def validate_sampling_rate(cls, v: float) -> float:
        """Validate sampling rate is between 0.0 and 1.0."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("langsmith_sampling_rate must be between 0.0 and 1.0")
        return v

    @field_validator("langsmith_sampling_strategy")
    @classmethod
    def validate_sampling_strategy(cls, v: str) -> str:
        """Validate sampling strategy is valid."""
        allowed = ["always", "never", "adaptive"]
        if v not in allowed:
            raise ValueError(f"langsmith_sampling_strategy must be one of {allowed}")
        return v

    @field_validator("langsmith_api_key")
    @classmethod
    def validate_langsmith_key(cls, v: SecretStr | None, info) -> SecretStr | None:
        """Validate that LangSmith API key is set when tracing is enabled."""
        tracing_enabled = info.data.get("langsmith_tracing_enabled", False)
        if tracing_enabled and v is None:
            raise ValueError(
                "langsmith_api_key is required when langsmith_tracing_enabled is True"
            )
        return v


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
