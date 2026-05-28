"""Tests for the outreach module (email, WhatsApp, and personalizer)."""

import json
import smtplib
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from lead_agent.config import Settings
from lead_agent.database.models import Lead
from lead_agent.outreach.email_sender import EmailSender
from lead_agent.outreach.personalizer import MessagePersonalizer
from lead_agent.outreach.whatsapp_sender import WhatsAppSender

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


@pytest.fixture
def settings():
    """Create a test Settings instance."""
    return Settings(
        smtp_host="smtp.test.com",
        smtp_port=587,
        smtp_user="test@abetworks.in",
        smtp_password="testpass",
        sender_email="hello@abetworks.in",
        twilio_account_sid="ACtest123",
        twilio_auth_token="testtoken",
        twilio_whatsapp_from="whatsapp:+14155238886",
        business_name="ABEtworks",
        business_services="website building,CRM,digital marketing,AI tools",
        owner_phone="+91-9876543210",
    )


@pytest.fixture
def sample_lead():
    """Create a sample Lead instance."""
    lead = Lead(
        id=1,
        business_name="Test Restaurant",
        phone="+91-9876543210",
        email="owner@testrestaurant.com",
        category="restaurant",
        status="new",
        enrichment_data=json.dumps({
            "has_website": False,
            "has_social_media": True,
            "owner_name": "Raj Kumar",
            "city": "Mumbai",
        }),
    )
    return lead


@pytest.fixture
def email_sender(settings):
    """Create an EmailSender with test settings."""
    return EmailSender(settings=settings, templates_dir=TEMPLATES_DIR)


@pytest.fixture
def whatsapp_sender(settings):
    """Create a WhatsAppSender with test settings."""
    sender = WhatsAppSender(settings=settings, templates_dir=TEMPLATES_DIR)
    sender._rate_limit_delay = 0  # No delay in tests
    return sender


@pytest.fixture
def personalizer(settings):
    """Create a MessagePersonalizer with test settings."""
    return MessagePersonalizer(settings=settings)


class TestEmailSender:
    """Tests for the EmailSender class."""

    def test_render_template_initial_outreach(self, email_sender):
        """Test rendering the initial outreach email template."""
        context = {
            "owner_name": "Raj Kumar",
            "business_name": "Test Restaurant",
            "pain_point": "We noticed your business does not have a website yet.",
            "service_offering": "online ordering website, Google Business optimization",
            "category": "restaurant",
            "city": "Mumbai",
            "sender_name": "ABEtworks",
            "sender_services": "website building, CRM, digital marketing",
            "sender_email": "hello@abetworks.in",
            "sender_phone": "+91-9876543210",
        }
        result = email_sender.render_template("initial_outreach.html", context)
        assert "Raj Kumar" in result
        assert "Test Restaurant" in result
        assert "abetworks.in" in result

    def test_render_template_follow_up(self, email_sender):
        """Test rendering the follow-up email template."""
        context = {
            "owner_name": "Priya",
            "business_name": "Stylish Salon",
            "service_offering": "booking website, appointment scheduling",
            "category": "salon",
            "city": "Delhi",
            "sender_name": "ABEtworks",
            "sender_email": "hello@abetworks.in",
            "sender_phone": "+91-9876543210",
        }
        result = email_sender.render_template("follow_up.html", context)
        assert "Priya" in result
        assert "Stylish Salon" in result
        assert "ABEtworks" in result

    def test_render_template_festival_wish(self, email_sender):
        """Test rendering the festival wish email template."""
        context = {
            "owner_name": "Amit",
            "business_name": "Amit Electronics",
            "festival_name": "Diwali",
            "category": "retail",
            "sender_name": "ABEtworks",
            "sender_email": "hello@abetworks.in",
            "sender_phone": "+91-9876543210",
        }
        result = email_sender.render_template("festival_wish.html", context)
        assert "Diwali" in result
        assert "Amit" in result
        assert "ABEtworks" in result

    def test_render_template_discount_offer(self, email_sender):
        """Test rendering the discount offer email template."""
        context = {
            "owner_name": "Sunita",
            "business_name": "Sunita Gym",
            "discount_percent": "20",
            "offer_expiry": "31st December 2024",
            "service_offering": "membership management website",
            "category": "gym",
            "city": "Pune",
            "sender_name": "ABEtworks",
            "sender_email": "hello@abetworks.in",
            "sender_phone": "+91-9876543210",
        }
        result = email_sender.render_template("discount_offer.html", context)
        assert "20%" in result
        assert "Sunita Gym" in result
        assert "31st December 2024" in result

    @patch("lead_agent.outreach.email_sender.smtplib.SMTP")
    def test_send_email_success(self, mock_smtp_class, email_sender):
        """Test successful email sending."""
        mock_server = MagicMock()
        mock_smtp_class.return_value = mock_server

        result = email_sender.send_email(
            to_email="test@example.com",
            subject="Test Subject",
            html_body="<p>Hello</p>",
            plain_body="Hello",
        )

        assert result is True
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once_with("test@abetworks.in", "testpass")
        mock_server.sendmail.assert_called_once()
        mock_server.quit.assert_called_once()

    @patch("lead_agent.outreach.email_sender.smtplib.SMTP")
    def test_send_email_failure_retries(self, mock_smtp_class, email_sender):
        """Test email retry logic on SMTP failure."""
        email_sender._retry_delay = 0  # No delay in tests
        mock_server = MagicMock()
        mock_server.sendmail.side_effect = smtplib.SMTPException("Connection failed")
        mock_smtp_class.return_value = mock_server

        result = email_sender.send_email(
            to_email="test@example.com",
            subject="Test",
            html_body="<p>Hello</p>",
        )

        assert result is False
        assert mock_server.sendmail.call_count == 3  # max retries

    @patch("lead_agent.outreach.email_sender.smtplib.SMTP")
    def test_send_email_tracks_interaction(self, mock_smtp_class, email_sender):
        """Test that successful email send tracks interaction in database."""
        mock_server = MagicMock()
        mock_smtp_class.return_value = mock_server
        mock_store = MagicMock()
        email_sender.store = mock_store

        email_sender.send_email(
            to_email="test@example.com",
            subject="Test Subject",
            html_body="<p>Hello</p>",
            lead_id=42,
        )

        mock_store.add_interaction.assert_called_once_with(
            lead_id=42,
            channel="email",
            direction="outbound",
            message="Test Subject",
            intent="outreach",
        )

    @patch("lead_agent.outreach.email_sender.smtplib.SMTP")
    def test_send_bulk(self, mock_smtp_class, email_sender):
        """Test bulk email sending."""
        email_sender._rate_limit_delay = 0
        mock_server = MagicMock()
        mock_smtp_class.return_value = mock_server

        recipients = [
            {
                "email": "a@test.com",
                "owner_name": "A",
                "business_name": "Biz A",
                "pain_point": "No website",
                "service_offering": "web dev",
                "category": "retail",
                "city": "Delhi",
                "sender_name": "ABEtworks",
                "sender_services": "web, crm",
                "sender_email": "hello@abetworks.in",
                "sender_phone": "+91-9876543210",
            },
            {
                "email": "b@test.com",
                "owner_name": "B",
                "business_name": "Biz B",
                "pain_point": "Outdated design",
                "service_offering": "redesign",
                "category": "salon",
                "city": "Mumbai",
                "sender_name": "ABEtworks",
                "sender_services": "web, crm",
                "sender_email": "hello@abetworks.in",
                "sender_phone": "+91-9876543210",
            },
        ]

        results = email_sender.send_bulk(
            recipients=recipients,
            template_name="initial_outreach.html",
            subject="Grow Online",
        )

        assert results["a@test.com"] is True
        assert results["b@test.com"] is True


class TestWhatsAppSender:
    """Tests for the WhatsAppSender class."""

    def test_render_template_initial_outreach(self, whatsapp_sender):
        """Test rendering the initial WhatsApp outreach template."""
        context = {
            "owner_name": "Raj Kumar",
            "business_name": "Test Restaurant",
            "pain_point": "We noticed your business does not have a website yet.",
            "service_offering": "online ordering website",
            "category": "restaurant",
            "city": "Mumbai",
            "sender_name": "ABEtworks",
            "sender_phone": "+91-9876543210",
        }
        result = whatsapp_sender.render_template("initial_outreach.txt", context)
        assert "Raj Kumar" in result
        assert "Test Restaurant" in result
        assert "ABEtworks" in result

    def test_render_template_follow_up(self, whatsapp_sender):
        """Test rendering the follow-up WhatsApp template."""
        context = {
            "owner_name": "Priya",
            "business_name": "Stylish Salon",
            "service_offering": "booking website",
            "category": "salon",
            "city": "Delhi",
            "sender_name": "ABEtworks",
            "sender_phone": "+91-9876543210",
        }
        result = whatsapp_sender.render_template("follow_up.txt", context)
        assert "Priya" in result
        assert "Stylish Salon" in result

    def test_render_template_festival_wish(self, whatsapp_sender):
        """Test rendering the festival wish WhatsApp template."""
        context = {
            "owner_name": "Amit",
            "business_name": "Amit Electronics",
            "festival_name": "Diwali",
            "category": "retail",
            "sender_phone": "+91-9876543210",
        }
        result = whatsapp_sender.render_template("festival_wish.txt", context)
        assert "Diwali" in result
        assert "Amit" in result

    def test_render_template_discount_offer(self, whatsapp_sender):
        """Test rendering the discount offer WhatsApp template."""
        context = {
            "owner_name": "Sunita",
            "business_name": "Sunita Gym",
            "discount_percent": "20",
            "offer_expiry": "31st December 2024",
            "service_offering": "membership management website",
            "category": "gym",
            "city": "Pune",
            "sender_phone": "+91-9876543210",
        }
        result = whatsapp_sender.render_template("discount_offer.txt", context)
        assert "20%" in result
        assert "Sunita Gym" in result

    @patch("lead_agent.outreach.whatsapp_sender.Client")
    def test_send_message_success(self, mock_client_class, whatsapp_sender):
        """Test successful WhatsApp message send."""
        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_message.sid = "SM12345"
        mock_client.messages.create.return_value = mock_message
        mock_client_class.return_value = mock_client

        result = whatsapp_sender.send_message(
            to_phone="+919876543210",
            body="Hello, this is a test message!",
        )

        assert result is True
        mock_client.messages.create.assert_called_once_with(
            from_="whatsapp:+14155238886",
            to="whatsapp:+919876543210",
            body="Hello, this is a test message!",
        )

    @patch("lead_agent.outreach.whatsapp_sender.Client")
    def test_send_message_with_media(self, mock_client_class, whatsapp_sender):
        """Test WhatsApp message with media attachment."""
        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_message.sid = "SM12345"
        mock_client.messages.create.return_value = mock_message
        mock_client_class.return_value = mock_client

        result = whatsapp_sender.send_message(
            to_phone="+919876543210",
            body="Check this out!",
            media_url="https://example.com/image.jpg",
        )

        assert result is True
        mock_client.messages.create.assert_called_once_with(
            from_="whatsapp:+14155238886",
            to="whatsapp:+919876543210",
            body="Check this out!",
            media_url=["https://example.com/image.jpg"],
        )

    @patch("lead_agent.outreach.whatsapp_sender.Client")
    def test_send_message_failure(self, mock_client_class, whatsapp_sender):
        """Test WhatsApp message failure handling."""
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = Exception("API Error")
        mock_client_class.return_value = mock_client

        result = whatsapp_sender.send_message(
            to_phone="+919876543210",
            body="Hello!",
        )

        assert result is False

    @patch("lead_agent.outreach.whatsapp_sender.Client")
    def test_send_message_tracks_interaction(self, mock_client_class, whatsapp_sender):
        """Test that successful message send tracks interaction in database."""
        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_message.sid = "SM12345"
        mock_client.messages.create.return_value = mock_message
        mock_client_class.return_value = mock_client
        mock_store = MagicMock()
        whatsapp_sender.store = mock_store

        whatsapp_sender.send_message(
            to_phone="+919876543210",
            body="Hello!",
            lead_id=7,
        )

        mock_store.add_interaction.assert_called_once_with(
            lead_id=7,
            channel="whatsapp",
            direction="outbound",
            message="Hello!",
            intent="outreach",
        )

    @patch("lead_agent.outreach.whatsapp_sender.Client")
    def test_send_bulk(self, mock_client_class, whatsapp_sender):
        """Test bulk WhatsApp sending."""
        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_message.sid = "SM12345"
        mock_client.messages.create.return_value = mock_message
        mock_client_class.return_value = mock_client

        recipients = [
            {
                "phone": "+919876543210",
                "owner_name": "A",
                "business_name": "Biz A",
                "pain_point": "No website",
                "service_offering": "web dev",
                "category": "retail",
                "city": "Delhi",
                "sender_name": "ABEtworks",
                "sender_phone": "+91-9876543210",
            },
            {
                "phone": "+919876543211",
                "owner_name": "B",
                "business_name": "Biz B",
                "pain_point": "Outdated",
                "service_offering": "redesign",
                "category": "salon",
                "city": "Mumbai",
                "sender_name": "ABEtworks",
                "sender_phone": "+91-9876543210",
            },
        ]

        results = whatsapp_sender.send_bulk(
            recipients=recipients,
            template_name="initial_outreach.txt",
        )

        assert results["+919876543210"] is True
        assert results["+919876543211"] is True


class TestMessagePersonalizer:
    """Tests for the MessagePersonalizer class."""

    def test_personalize_basic(self, personalizer, sample_lead):
        """Test basic personalization with enrichment data."""
        context = personalizer.personalize(sample_lead)

        assert context["business_name"] == "Test Restaurant"
        assert context["owner_name"] == "Raj Kumar"
        assert context["category"] == "restaurant"
        assert context["city"] == "Mumbai"
        assert "website" in context["pain_point"].lower()
        assert "online ordering" in context["service_offering"]

    def test_personalize_no_enrichment(self, personalizer):
        """Test personalization when no enrichment data is available."""
        lead = Lead(
            id=2,
            business_name="Simple Shop",
            category="retail",
            enrichment_data=None,
        )
        context = personalizer.personalize(lead)

        assert context["business_name"] == "Simple Shop"
        assert context["owner_name"] == "Simple Shop"
        assert context["category"] == "retail"
        assert "e-commerce" in context["service_offering"]

    def test_personalize_extra_context(self, personalizer, sample_lead):
        """Test personalization with extra context variables."""
        extra = {"discount_percent": "25", "festival_name": "Diwali"}
        context = personalizer.personalize(sample_lead, extra_context=extra)

        assert context["discount_percent"] == "25"
        assert context["festival_name"] == "Diwali"
        assert context["business_name"] == "Test Restaurant"

    def test_personalize_outdated_website(self, personalizer):
        """Test pain point detection for outdated website."""
        lead = Lead(
            id=3,
            business_name="Old Cafe",
            category="restaurant",
            enrichment_data=json.dumps({
                "has_website": True,
                "website_quality": "outdated",
                "owner_name": "Kumar",
                "city": "Bangalore",
            }),
        )
        context = personalizer.personalize(lead)
        assert "redesign" in context["pain_point"].lower() or "modern" in context["pain_point"].lower()

    def test_personalize_no_social_media(self, personalizer):
        """Test pain point detection for missing social media."""
        lead = Lead(
            id=4,
            business_name="New Gym",
            category="gym",
            enrichment_data=json.dumps({
                "has_website": True,
                "has_social_media": False,
                "owner_name": "Vikram",
                "city": "Hyderabad",
            }),
        )
        context = personalizer.personalize(lead)
        assert "social media" in context["pain_point"].lower()

    def test_personalize_unknown_category(self, personalizer):
        """Test service offering for unknown category."""
        lead = Lead(
            id=5,
            business_name="Mystery Biz",
            category="unusual_category",
            enrichment_data=json.dumps({"owner_name": "Xyz"}),
        )
        context = personalizer.personalize(lead)
        assert "professional website" in context["service_offering"]

    def test_personalize_invalid_enrichment_json(self, personalizer):
        """Test handling of invalid JSON in enrichment_data."""
        lead = Lead(
            id=6,
            business_name="Broken Data",
            category="retail",
            enrichment_data="not valid json {{{",
        )
        context = personalizer.personalize(lead)
        assert context["business_name"] == "Broken Data"
        assert context["owner_name"] == "Broken Data"  # falls back to business name


class TestTemplateFiles:
    """Tests to verify template files exist and are valid Jinja2."""

    @pytest.mark.parametrize("template_file", [
        "email/initial_outreach.html",
        "email/follow_up.html",
        "email/festival_wish.html",
        "email/discount_offer.html",
    ])
    def test_email_templates_exist(self, template_file):
        """Test that email template files exist."""
        path = TEMPLATES_DIR / template_file
        assert path.exists(), f"Template not found: {path}"

    @pytest.mark.parametrize("template_file", [
        "whatsapp/initial_outreach.txt",
        "whatsapp/follow_up.txt",
        "whatsapp/festival_wish.txt",
        "whatsapp/discount_offer.txt",
    ])
    def test_whatsapp_templates_exist(self, template_file):
        """Test that WhatsApp template files exist."""
        path = TEMPLATES_DIR / template_file
        assert path.exists(), f"Template not found: {path}"

    @pytest.mark.parametrize("template_file", [
        "email/initial_outreach.html",
        "email/follow_up.html",
        "email/festival_wish.html",
        "email/discount_offer.html",
    ])
    def test_email_templates_contain_abetworks_branding(self, template_file):
        """Test that email templates contain ABEtworks branding."""
        path = TEMPLATES_DIR / template_file
        content = path.read_text()
        assert "abetworks" in content.lower() or "ABEtworks" in content

    @pytest.mark.parametrize("template_file", [
        "whatsapp/initial_outreach.txt",
        "whatsapp/follow_up.txt",
        "whatsapp/festival_wish.txt",
        "whatsapp/discount_offer.txt",
    ])
    def test_whatsapp_templates_contain_abetworks_branding(self, template_file):
        """Test that WhatsApp templates contain ABEtworks branding."""
        path = TEMPLATES_DIR / template_file
        content = path.read_text()
        assert "ABEtworks" in content
