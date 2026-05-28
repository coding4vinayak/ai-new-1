"""Tests for the configuration system."""

import os

from lead_agent.config import Settings


def test_settings_defaults():
    """Test that Settings loads with sensible defaults."""
    settings = Settings(
        _env_file=None,
        openai_api_key="test-key",
        google_maps_api_key="test-maps-key",
    )
    assert settings.business_name == "ABEtworks"
    assert settings.database_url == "sqlite:///leads.db"
    assert settings.smtp_host == "smtp.gmail.com"
    assert settings.smtp_port == 587


def test_settings_services_list():
    """Test that services_list property splits correctly."""
    settings = Settings(
        _env_file=None,
        business_services="web,crm,marketing",
    )
    assert settings.services_list == ["web", "crm", "marketing"]


def test_settings_from_env_file(tmp_path):
    """Test loading settings from an env file."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "OPENAI_API_KEY=sk-test123\n"
        "BUSINESS_NAME=TestBusiness\n"
        "DATABASE_URL=sqlite:///test.db\n"
    )
    settings = Settings(_env_file=str(env_file))
    assert settings.openai_api_key == "sk-test123"
    assert settings.business_name == "TestBusiness"
    assert settings.database_url == "sqlite:///test.db"


def test_settings_custom_values():
    """Test that custom values override defaults."""
    settings = Settings(
        _env_file=None,
        business_name="CustomBiz",
        owner_email="test@example.com",
        owner_phone="+1234567890",
    )
    assert settings.business_name == "CustomBiz"
    assert settings.owner_email == "test@example.com"
    assert settings.owner_phone == "+1234567890"
