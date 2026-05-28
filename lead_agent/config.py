"""Configuration management using pydantic BaseSettings."""

from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    # OpenAI
    openai_api_key: str = Field(default="", description="OpenAI API key")

    # Google Maps
    google_maps_api_key: str = Field(default="", description="Google Maps API key")

    # SMTP
    smtp_host: str = Field(default="smtp.gmail.com", description="SMTP server host")
    smtp_port: int = Field(default=587, description="SMTP server port")
    smtp_user: str = Field(default="", description="SMTP username")
    smtp_password: str = Field(default="", description="SMTP password")
    sender_email: str = Field(default="", description="Sender email address")

    # Twilio
    twilio_account_sid: str = Field(default="", description="Twilio Account SID")
    twilio_auth_token: str = Field(default="", description="Twilio Auth Token")
    twilio_whatsapp_from: str = Field(
        default="whatsapp:+14155238886", description="Twilio WhatsApp sender number"
    )

    # Owner contact
    owner_phone: str = Field(default="", description="Owner phone number")
    owner_email: str = Field(default="", description="Owner email address")

    # Business
    business_name: str = Field(default="ABEtworks", description="Business name")
    business_services: str = Field(
        default="website building,CRM,digital marketing,AI tools",
        description="Comma-separated list of services",
    )

    # Database
    database_url: str = Field(
        default="sqlite:///leads.db", description="Database connection URL"
    )

    # Webhooks
    webhook_api_key: str = Field(
        default="", description="API key for authenticating email webhook requests"
    )

    @property
    def services_list(self) -> List[str]:
        """Return business services as a list."""
        return [s.strip() for s in self.business_services.split(",")]

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }
