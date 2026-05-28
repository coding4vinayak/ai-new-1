"""Tests for the LeadGenAgent orchestrator and webhook listener."""

from unittest.mock import MagicMock, patch

import pytest

from lead_agent.agent import LeadGenAgent, RunMode
from lead_agent.config import Settings


class TestLeadGenAgent:
    """Tests for LeadGenAgent class."""

    def _make_settings(self):
        """Create test settings with in-memory database."""
        return Settings(
            database_url="sqlite:///:memory:",
            business_name="TestBusiness",
            business_services="web design,SEO",
            openai_api_key="test-key",
            google_maps_api_key="test-key",
        )

    def test_init(self):
        """Agent initializes without errors."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        assert agent.settings.business_name == "TestBusiness"
        assert agent._initialized is False

    def test_initialize(self):
        """Agent initialize sets up database."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        assert agent._initialized is True

    def test_get_status(self):
        """get_status returns expected fields."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        status = agent.get_status()
        assert status["initialized"] is True
        assert status["running"] is False
        assert status["business_name"] == "TestBusiness"
        assert "web design" in status["services"]
        assert "SEO" in status["services"]
        assert "active_campaigns" in status
        assert "upcoming_festivals" in status

    def test_store_property(self):
        """store property lazily creates LeadStore."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        store = agent.store
        assert store is not None
        # Same instance returned on second access
        assert agent.store is store

    def test_festival_calendar_property(self):
        """festival_calendar property lazily creates FestivalCalendar."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        cal = agent.festival_calendar
        assert cal is not None
        assert agent.festival_calendar is cal

    def test_campaign_scheduler_property(self):
        """campaign_scheduler property lazily creates CampaignScheduler."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        scheduler = agent.campaign_scheduler
        assert scheduler is not None
        assert agent.campaign_scheduler is scheduler

    def test_conversation_manager_property(self):
        """conversation_manager property lazily creates ConversationManager."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        cm = agent.conversation_manager
        assert cm is not None
        assert agent.conversation_manager is cm

    def test_run_scrape_mode(self):
        """run in scrape mode calls _run_scrape."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(agent, "_run_scrape") as mock_scrape:
            agent.run(mode=RunMode.SCRAPE, loop=False)
            mock_scrape.assert_called_once()

    def test_run_outreach_mode(self):
        """run in outreach mode calls _run_outreach."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(agent, "_run_outreach") as mock_outreach:
            agent.run(mode=RunMode.OUTREACH, loop=False)
            mock_outreach.assert_called_once()

    def test_run_nurture_mode(self):
        """run in nurture mode calls _run_nurture."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(agent, "_run_nurture") as mock_nurture:
            agent.run(mode=RunMode.NURTURE, loop=False)
            mock_nurture.assert_called_once()

    def test_run_listen_mode(self):
        """run in listen mode calls _run_listen."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(agent, "_run_listen") as mock_listen:
            agent.run(mode=RunMode.LISTEN, loop=False)
            mock_listen.assert_called_once()

    def test_run_full_mode(self):
        """run in full mode calls _run_full."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(agent, "_run_full") as mock_full:
            agent.run(mode=RunMode.FULL, loop=False)
            mock_full.assert_called_once()

    def test_stop(self):
        """stop sets _running to False."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent._running = True
        agent.stop()
        assert agent._running is False

    def test_run_outreach_outside_business_hours(self):
        """Outreach skips when outside business hours."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(
            agent.campaign_scheduler, "is_business_hours", return_value=False
        ):
            results = agent._run_outreach()
            assert results["emails_sent"] == 0
            assert results["whatsapp_sent"] == 0

    def test_run_nurture_outside_business_hours(self):
        """Nurture skips when outside business hours."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()
        with patch.object(
            agent.campaign_scheduler, "is_business_hours", return_value=False
        ):
            results = agent._run_nurture()
            assert results["messages_sent"] == 0


class TestWebhookListener:
    """Tests for the webhook listener."""

    def test_create_app_import(self):
        """create_app can be imported."""
        from lead_agent.webhooks.listener import create_app
        assert callable(create_app)

    def test_create_app_returns_fastapi_app(self):
        """create_app returns a FastAPI application."""
        from lead_agent.webhooks.listener import create_app
        app = create_app()
        # Check it has routes
        routes = [r.path for r in app.routes]
        assert "/health" in routes
        assert "/webhooks/whatsapp" in routes
        assert "/webhooks/email" in routes

    @pytest.fixture
    def client(self):
        """Create a test client for the webhook app."""
        from fastapi.testclient import TestClient
        from lead_agent.webhooks.listener import create_app
        app = create_app()
        return TestClient(app)

    def test_health_check(self, client):
        """Health endpoint returns ok."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"

    def test_whatsapp_webhook_empty_body(self, client):
        """WhatsApp webhook handles empty body gracefully."""
        response = client.post(
            "/webhooks/whatsapp",
            data={"From": "whatsapp:+919876543210", "Body": ""},
        )
        assert response.status_code == 200
        assert "<Response></Response>" in response.text

    def test_whatsapp_webhook_with_message(self, client):
        """WhatsApp webhook processes a message."""
        response = client.post(
            "/webhooks/whatsapp",
            data={
                "From": "whatsapp:+919876543210",
                "Body": "I am interested in your services",
                "MessageSid": "SM123",
                "AccountSid": "AC123",
            },
        )
        assert response.status_code == 200
        assert "<Response>" in response.text

    def test_email_webhook_empty_body(self, client):
        """Email webhook handles empty body."""
        response = client.post(
            "/webhooks/email",
            json={
                "from": "test@example.com",
                "subject": "Re: Our services",
                "text": "",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ignored"

    def test_email_webhook_with_message(self, client):
        """Email webhook processes a message."""
        response = client.post(
            "/webhooks/email",
            json={
                "from": "lead@example.com",
                "subject": "Re: Your offer",
                "text": "Yes, I want to know more about pricing",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "processed"
        assert "intent" in data
        assert "action" in data

    def test_email_webhook_invalid_json(self, client):
        """Email webhook handles invalid JSON."""
        response = client.post(
            "/webhooks/email",
            content=b"not json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 400

    def test_whatsapp_verification_get(self, client):
        """WhatsApp GET endpoint returns OK."""
        response = client.get("/webhooks/whatsapp")
        assert response.status_code == 200


class TestMainCLI:
    """Tests for the CLI entry point."""

    def test_help_output(self):
        """--help shows usage information."""
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, "-m", "lead_agent", "--help"],
            capture_output=True,
            text=True,
            cwd="/projects/sandbox/ai-new-1",
        )
        assert result.returncode == 0
        assert "scrape" in result.stdout
        assert "outreach" in result.stdout
        assert "nurture" in result.stdout
        assert "listen" in result.stdout
        assert "full" in result.stdout

    def test_create_parser(self):
        """create_parser produces expected argument structure."""
        from lead_agent.main import create_parser
        parser = create_parser()
        # Parse with defaults
        args = parser.parse_args([])
        assert args.mode == "full"
        assert args.init_db is False
        assert args.loop is False
        assert args.interval == 300

    def test_create_parser_modes(self):
        """create_parser accepts all valid modes."""
        from lead_agent.main import create_parser
        parser = create_parser()
        for mode in ["scrape", "outreach", "nurture", "listen", "full"]:
            args = parser.parse_args([mode])
            assert args.mode == mode
