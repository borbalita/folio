import uuid
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from openai.types.shared import ReasoningEffort
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    database_url: str
    openai_api_key: str
    openai_chat_model: str
    openai_embedding_model: str
    openai_embedding_dimensions: int = Field(gt=0)
    allowed_origins: Annotated[list[str], NoDecode]
    log_level: LogLevel = "INFO"
    retrieval_candidate_k: int = Field(default=50, gt=0)
    retrieval_top_k: int = Field(default=10, gt=0)
    retrieval_rrf_k: int = Field(default=60, gt=0)
    retrieval_neighbor_radius: int = Field(default=1, ge=0)
    retrieval_fts_config: str = "english"
    # User/assistant pairs of the thread sent with each turn; 0 turns history off.
    chat_history_turns: int = Field(default=10, ge=0)
    # Every memory goes into each turn's instructions, so these bound the prompt.
    # The user_memories length check mirrors memory_max_chars; change both together.
    memory_max_items: int = Field(default=50, gt=0)
    memory_max_chars: int = Field(default=300, gt=0)
    environment: Literal["local", "production"] = "local"
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str | None = None
    yahoo_email: str | None = None
    yahoo_app_password: str | None = None
    email_agent_owner_user_id: uuid.UUID | None = None
    finance_owner_user_id: uuid.UUID | None = None
    demo_user_id: uuid.UUID | None = None
    typesafe_api_key: str | None = None
    # Evals only: the Claude judge. The app itself never calls Anthropic.
    anthropic_api_key: str | None = None
    enable_banking_app_id: str | None = None
    enable_banking_private_key: str | None = None
    enable_banking_redirect_url: str | None = None
    # Telegram notifications; off unless all three are set.
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    app_url: str | None = None
    typesafe_label_model: str = "jev-latest"
    email_rerank: bool = True
    email_rerank_candidates: int = Field(default=20, gt=0)
    attachment_max_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    email_timezone: str = "Europe/Berlin"
    news_match_window_hours: int = Field(default=48, gt=0)
    # Unset: extraction uses openai_chat_model at the model's default effort.
    news_extraction_model: str | None = None
    news_extraction_reasoning_effort: ReasoningEffort | None = None
    invoice_extraction_model: str = "gpt-6.1-sol"
    # A cheap first look: is there an invoice to pay at all? Extraction runs only on a yes.
    invoice_check_model: str = "gpt-6-luna"
    invoice_check_reasoning_effort: ReasoningEffort | None = "none"
    # Layer 4 of the expense classifier: debits no rule, trip or past correction covers.
    expense_classifier_model: str = "gpt-6-luna"
    ai_newsletter_domains: Annotated[dict[str, str], NoDecode] = {}
    openai_realtime_model: str = "gpt-realtime-2.1"
    # Chat dictation: one recorded clip per request.
    openai_transcribe_model: str = "gpt-transcribe"
    # Conversation mode in the chats: Realtime only listens and reads answers aloud.
    openai_voice_model: str = "gpt-realtime-2.1-mini"
    voice_session_max_seconds: int = Field(default=600, gt=0)
    # Realtime audio is billed per minute, and the demo login is public.
    phone_call_max_seconds: int = Field(default=300, gt=0)
    phone_calls_per_hour: int = Field(default=10, gt=0)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def rerank_needs_typesafe(self) -> "Settings":
        if self.email_rerank and not self.typesafe_api_key:
            raise ValueError(
                "EMAIL_RERANK needs TYPESAFE_API_KEY; set it or EMAIL_RERANK=false"
            )
        return self

    @model_validator(mode="after")
    def demo_user_is_not_the_owner(self) -> "Settings":
        if self.demo_user_id and self.demo_user_id == self.finance_owner_user_id:
            raise ValueError("DEMO_USER_ID must not be the finance owner")
        if self.demo_user_id and self.demo_user_id == self.email_agent_owner_user_id:
            raise ValueError("DEMO_USER_ID must not be the email agent owner")
        return self

    @field_validator("email_timezone")
    @classmethod
    def timezone_exists(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.upper()

    @field_validator(
        "yahoo_email",
        "yahoo_app_password",
        "typesafe_api_key",
        "anthropic_api_key",
        "news_extraction_model",
        "news_extraction_reasoning_effort",
        "enable_banking_app_id",
        "enable_banking_private_key",
        "enable_banking_redirect_url",
        "telegram_bot_token",
        "telegram_chat_id",
        "app_url",
        mode="before",
    )
    @classmethod
    def blank_optional_str(cls, value: str | None) -> str | None:
        if value is None or not str(value).strip():
            return None
        return str(value).strip()

    @field_validator("enable_banking_private_key")
    @classmethod
    def private_key_newlines(cls, value: str | None) -> str | None:
        # Railway variables often hold the PEM on one line with literal "\n".
        return value.replace("\\n", "\n") if value else value

    @field_validator(
        "email_agent_owner_user_id",
        "finance_owner_user_id",
        "demo_user_id",
        mode="before",
    )
    @classmethod
    def blank_optional_uuid(
        cls, value: str | uuid.UUID | None
    ) -> str | uuid.UUID | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return value

    @field_validator("ai_newsletter_domains", mode="before")
    @classmethod
    def parse_newsletter_domains(cls, value: object) -> dict[str, str]:
        if value is None or value == "":
            return {}
        if isinstance(value, dict):
            return {
                str(key).strip().lower(): str(item).strip()
                for key, item in value.items()
            }
        mapping: dict[str, str] = {}
        for part in str(value).split(","):
            if "=" not in part:
                continue
            sender, source = part.split("=", 1)
            sender = sender.strip().lower()
            source = source.strip()
            if sender and source:
                mapping[sender] = source
        return mapping


settings = Settings()
