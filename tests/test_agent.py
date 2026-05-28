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
    def client(self, tmp_path):
        """Create a test client for the webhook app."""
        from fastapi.testclient import TestClient
        from lead_agent.webhooks.listener import create_app
        from lead_agent.database.store import LeadStore

        store = LeadStore(database_url=f"sqlite:///{tmp_path}/test_webhooks.db")
        store.init_db()
        app = create_app(store=store)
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


class TestAgentScrapeIntegration:
    """Tests for the fixed _run_scrape pipeline using the correct API."""

    def _make_settings(self):
        return Settings(
            database_url="sqlite:///:memory:",
            business_name="TestBusiness",
            business_services="web design",
            openai_api_key="test-key",
            google_maps_api_key="test-key",
        )

    def test_run_scrape_calls_search(self):
        """_run_scrape calls scraper.search() (not search_places)."""
        from lead_agent.scraper.google_maps import ScrapedLead

        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()

        mock_lead = ScrapedLead(
            business_name="Test Biz",
            phone="+919999999999",
            address="123 Mumbai",
            category="restaurant",
        )

        mock_scraper = MagicMock()
        mock_scraper.search.return_value = [mock_lead]
        agent._scraper = mock_scraper

        with patch.object(agent.store, "lead_exists", return_value=False):
            with patch.object(agent.store, "add_lead") as mock_add:
                mock_add.return_value = MagicMock(business_name="Test Biz")
                result = agent._run_scrape()

        mock_scraper.search.assert_called_once_with(query="web design businesses near me", max_results=10)
        mock_add.assert_called_once()
        # Verify it uses to_lead_kwargs()
        call_kwargs = mock_add.call_args[1]
        assert call_kwargs["business_name"] == "Test Biz"
        assert call_kwargs["source"] == "google_maps"

    def test_run_scrape_skips_duplicates(self):
        """_run_scrape skips leads that already exist in the database."""
        from lead_agent.scraper.google_maps import ScrapedLead

        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()

        mock_lead = ScrapedLead(
            business_name="Existing Biz",
            phone="+919999999999",
            address="123 Mumbai",
        )

        mock_scraper = MagicMock()
        mock_scraper.search.return_value = [mock_lead]
        agent._scraper = mock_scraper

        with patch.object(agent.store, "lead_exists", return_value=True):
            with patch.object(agent.store, "add_lead") as mock_add:
                agent._run_scrape()

        # Should NOT call add_lead because lead_exists returned True
        mock_add.assert_not_called()


class TestAgentOutreachIntegration:
    """Tests for the fixed _run_outreach pipeline using personalizer.personalize()."""

    def _make_settings(self):
        return Settings(
            database_url="sqlite:///:memory:",
            business_name="TestBusiness",
            business_services="web design",
            openai_api_key="test-key",
            google_maps_api_key="test-key",
        )

    def test_run_outreach_uses_personalizer_correctly(self):
        """_run_outreach calls personalizer.personalize(lead) then renders templates."""
        settings = self._make_settings()
        agent = LeadGenAgent(settings=settings)
        agent.initialize()

        mock_lead = MagicMock()
        mock_lead.id = 1
        mock_lead.business_name = "Outreach Corp"
        mock_lead.email = "test@outreach.com"
        mock_lead.phone = "+919876543210"

        context = {"business_name": "Outreach Corp", "owner_name": "Test Owner"}

        with patch.object(agent.campaign_scheduler, "is_business_hours", return_value=True):
            with patch.object(agent.campaign_scheduler, "can_send", return_value=True):
                with patch.object(agent.store, "list_leads_by_status", return_value=[mock_lead]):
                    with patch.object(agent.personalizer, "personalize", return_value=context) as mock_pers:
                        with patch.object(agent.email_sender, "render_template", return_value="<html>Hi</html>"):
                            with patch.object(agent.email_sender, "send_email", return_value=True):
                                with patch.object(agent.whatsapp_sender, "render_template", return_value="Hi"):
                                    with patch.object(agent.whatsapp_sender, "send_message", return_value=True):
                                        with patch.object(agent.store, "add_interaction"):
                                            with patch.object(agent.store, "update_lead"):
                                                result = agent._run_outreach()

        # Verify personalizer.personalize is called with the lead (not personalize_template)
        mock_pers.assert_called_once_with(mock_lead)
        assert result["emails_sent"] == 1
        assert result["whatsapp_sent"] == 1


class TestWebhookAuthentication:
    """Tests for webhook authentication mechanisms."""

    @pytest.fixture
    def authenticated_client(self, tmp_path):
        """Create a test client with authentication configured."""
        from fastapi.testclient import TestClient
        from lead_agent.webhooks.listener import create_app
        from lead_agent.database.store import LeadStore

        settings = Settings(
            database_url=f"sqlite:///{tmp_path}/test_auth.db",
            twilio_auth_token="test_twilio_token",
            webhook_api_key="test_secret_key",
        )
        store = LeadStore(database_url=settings.database_url)
        store.init_db()
        app = create_app(settings=settings, store=store)
        return TestClient(app)

    def test_whatsapp_webhook_rejects_missing_signature(self, authenticated_client):
        """WhatsApp webhook returns 403 when X-Twilio-Signature is missing."""
        response = authenticated_client.post(
            "/webhooks/whatsapp",
            data={
                "From": "whatsapp:+919876543210",
                "Body": "Hello",
                "MessageSid": "SM123",
                "AccountSid": "AC123",
            },
        )
        assert response.status_code == 403

    def test_email_webhook_rejects_missing_api_key(self, authenticated_client):
        """Email webhook returns 403 when X-Webhook-Key is missing."""
        response = authenticated_client.post(
            "/webhooks/email",
            json={
                "from": "someone@example.com",
                "subject": "Hello",
                "text": "I am interested",
            },
        )
        assert response.status_code == 403

    def test_email_webhook_rejects_wrong_api_key(self, authenticated_client):
        """Email webhook returns 403 with incorrect API key."""
        response = authenticated_client.post(
            "/webhooks/email",
            json={
                "from": "someone@example.com",
                "subject": "Hello",
                "text": "I am interested",
            },
            headers={"X-Webhook-Key": "wrong_key"},
        )
        assert response.status_code == 403

    def test_email_webhook_accepts_correct_api_key(self, authenticated_client):
        """Email webhook accepts requests with correct API key."""
        response = authenticated_client.post(
            "/webhooks/email",
            json={
                "from": "someone@example.com",
                "subject": "Hello",
                "text": "I am interested",
            },
            headers={"X-Webhook-Key": "test_secret_key"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "processed"


class TestWebhookLeadResolution:
    """Tests verifying webhooks resolve lead_id via the database."""

    @pytest.fixture
    def client_with_store(self, tmp_path):
        """Create a test client and store for lead resolution tests."""
        from fastapi.testclient import TestClient
        from lead_agent.webhooks.listener import create_app
        from lead_agent.database.store import LeadStore

        store = LeadStore(database_url=f"sqlite:///{tmp_path}/test_resolve.db")
        store.init_db()
        app = create_app(store=store)
        return TestClient(app), store

    def test_whatsapp_creates_lead_for_unknown_phone(self, client_with_store):
        """WhatsApp webhook creates a lead record for unknown sender."""
        client, store = client_with_store
        response = client.post(
            "/webhooks/whatsapp",
            data={
                "From": "whatsapp:+919876543210",
                "Body": "Hello!",
                "MessageSid": "SM123",
                "AccountSid": "AC123",
            },
        )
        assert response.status_code == 200
        # Verify a lead was created
        lead = store.find_lead_by_phone("+919876543210")
        assert lead is not None
        assert lead.source == "whatsapp_inbound"

    def test_whatsapp_resolves_existing_lead(self, client_with_store):
        """WhatsApp webhook resolves to existing lead by phone."""
        client, store = client_with_store
        existing = store.add_lead(
            business_name="Known Biz", phone="+919876543210", source="google_maps"
        )
        response = client.post(
            "/webhooks/whatsapp",
            data={
                "From": "whatsapp:+919876543210",
                "Body": "Hello again!",
                "MessageSid": "SM456",
                "AccountSid": "AC123",
            },
        )
        assert response.status_code == 200
        # Verify no new lead was created (still just one lead with this phone)
        interactions = store.get_interactions_for_lead(existing.id)
        assert len(interactions) >= 1

    def test_email_creates_lead_for_unknown_sender(self, client_with_store):
        """Email webhook creates a lead record for unknown sender."""
        client, store = client_with_store
        response = client.post(
            "/webhooks/email",
            json={
                "from": "new@example.com",
                "subject": "Inquiry",
                "text": "Tell me about your services",
            },
        )
        assert response.status_code == 200
        lead = store.find_lead_by_email("new@example.com")
        assert lead is not None
        assert lead.source == "email_inbound"


class TestConversationPersistence:
    """Tests for conversation state persistence via Interaction table."""

    def test_conversation_manager_accepts_store(self):
        """ConversationManager can be initialized with a store."""
        from lead_agent.intelligence.conversation_manager import ConversationManager
        mock_store = MagicMock()
        cm = ConversationManager(store=mock_store)
        assert cm._store is mock_store

    def test_conversation_rebuilds_from_interactions(self, tmp_path):
        """ConversationManager rebuilds state from stored interactions."""
        from lead_agent.database.store import LeadStore
        from lead_agent.intelligence.conversation_manager import (
            ConversationManager,
            ConversationState,
        )
        from lead_agent.intelligence.intent_classifier import Intent

        store = LeadStore(database_url=f"sqlite:///{tmp_path}/test_persist.db")
        store.init_db()

        # Create a lead and add interactions
        lead = store.add_lead(business_name="Persist Test", phone="+911111111111")
        store.add_interaction(
            lead_id=lead.id,
            channel="whatsapp",
            direction="inbound",
            message="Hello!",
            intent="GREETING",
        )
        store.add_interaction(
            lead_id=lead.id,
            channel="whatsapp",
            direction="outbound",
            message="Hi there!",
        )
        store.add_interaction(
            lead_id=lead.id,
            channel="whatsapp",
            direction="inbound",
            message="I am interested in your services",
            intent="INTERESTED",
        )

        # Create a new ConversationManager with the store
        cm = ConversationManager(store=store)
        conv = cm.get_or_create_conversation(lead.id, "Persist Test")

        # State should be ENGAGED (NEW -> WARMING via GREETING, WARMING -> ENGAGED via INTERESTED)
        assert conv.state == ConversationState.ENGAGED
        assert len(conv.messages) == 3
        assert conv.interaction_count == 2  # Only inbound messages count
