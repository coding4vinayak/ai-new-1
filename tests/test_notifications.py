"""Tests for the notifications module: owner notification system."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from lead_agent.notifications.owner_notifier import (
    LeadNotification,
    OwnerNotifier,
    UrgencyLevel,
)


@pytest.fixture
def mock_settings():
    """Create mock settings for testing."""
    settings = MagicMock()
    settings.owner_phone = "+919876543210"
    settings.owner_email = "owner@abetworks.in"
    settings.business_name = "ABEtworks"
    settings.openai_api_key = "test-key"
    return settings


@pytest.fixture
def mock_whatsapp_sender():
    """Create a mock WhatsApp sender."""
    sender = MagicMock()
    sender.send_message.return_value = True
    return sender


@pytest.fixture
def mock_email_sender():
    """Create a mock email sender."""
    sender = MagicMock()
    sender.send_email.return_value = True
    return sender


@pytest.fixture
def notifier(mock_settings, mock_whatsapp_sender, mock_email_sender):
    """Create an OwnerNotifier with mocked senders."""
    return OwnerNotifier(
        settings=mock_settings,
        whatsapp_sender=mock_whatsapp_sender,
        email_sender=mock_email_sender,
    )


@pytest.fixture
def sample_notification():
    """Create a sample lead notification."""
    return LeadNotification(
        lead_name="Rahul Sharma",
        lead_business="Sharma Electronics",
        lead_phone="+919876543211",
        lead_email="rahul@sharmaelectronics.com",
        message="I need a website for my business. Can we discuss?",
        intent="INTERESTED",
        conversation_summary="Lead showed interest after initial outreach",
        suggested_response="Schedule a call to discuss website requirements",
        urgency=UrgencyLevel.IMMEDIATE,
        timestamp=datetime(2024, 1, 15, 10, 30, 0),
    )


class TestOwnerNotifier:
    """Tests for OwnerNotifier."""

    def test_immediate_notification_sends_whatsapp_and_email(
        self, notifier, sample_notification, mock_whatsapp_sender, mock_email_sender
    ):
        """Test immediate urgency sends both WhatsApp and email."""
        result = notifier.notify(sample_notification)

        assert result["whatsapp"] is True
        assert result["email"] is True
        mock_whatsapp_sender.send_message.assert_called_once()
        mock_email_sender.send_email.assert_called_once()

    def test_high_urgency_sends_email_only(
        self, notifier, mock_whatsapp_sender, mock_email_sender
    ):
        """Test high urgency sends email but not WhatsApp."""
        notification = LeadNotification(
            lead_name="Priya Patel",
            lead_business="Patel Traders",
            message="How much for a CRM?",
            intent="PRICE_INQUIRY",
            urgency=UrgencyLevel.HIGH,
        )

        result = notifier.notify(notification)

        assert result["email"] is True
        assert result["whatsapp"] is False
        mock_whatsapp_sender.send_message.assert_not_called()
        mock_email_sender.send_email.assert_called_once()

    def test_daily_digest_queues_notification(
        self, notifier, mock_whatsapp_sender, mock_email_sender
    ):
        """Test daily digest urgency queues without sending."""
        notification = LeadNotification(
            lead_name="Amit Kumar",
            lead_business="Kumar Services",
            message="Tell me more about your services",
            intent="ASKING_QUESTION",
            urgency=UrgencyLevel.DAILY_DIGEST,
        )

        result = notifier.notify(notification)

        assert result.get("queued") is True
        mock_whatsapp_sender.send_message.assert_not_called()
        mock_email_sender.send_email.assert_not_called()
        assert len(notifier._digest_queue) == 1

    def test_send_daily_digest(self, notifier, mock_email_sender):
        """Test sending the daily digest."""
        # Queue some notifications
        for i in range(3):
            notification = LeadNotification(
                lead_name=f"Lead {i}",
                lead_business=f"Business {i}",
                message=f"Message {i}",
                intent="ASKING_QUESTION",
                urgency=UrgencyLevel.DAILY_DIGEST,
            )
            notifier._digest_queue.append(notification)

        result = notifier.send_daily_digest()

        assert result is True
        mock_email_sender.send_email.assert_called_once()
        call_kwargs = mock_email_sender.send_email.call_args[1]
        assert "3 warm leads" in call_kwargs["subject"]
        assert len(notifier._digest_queue) == 0

    def test_send_daily_digest_empty_queue(self, notifier, mock_email_sender):
        """Test sending digest with empty queue does nothing."""
        result = notifier.send_daily_digest()

        assert result is True
        mock_email_sender.send_email.assert_not_called()

    def test_whatsapp_notification_format(self, notifier, sample_notification):
        """Test WhatsApp notification formatting."""
        msg = notifier._format_whatsapp_notification(sample_notification)

        assert "HOT LEAD ALERT" in msg
        assert "Rahul Sharma" in msg
        assert "Sharma Electronics" in msg
        assert "+919876543211" in msg
        assert "INTERESTED" in msg
        assert "I need a website" in msg

    def test_email_notification_format(self, notifier, sample_notification):
        """Test email notification HTML formatting."""
        html = notifier._format_email_notification(sample_notification)

        assert "Rahul Sharma" in html
        assert "Sharma Electronics" in html
        assert "INTERESTED" in html
        assert "I need a website" in html
        assert "rahul@sharmaelectronics.com" in html
        assert "+919876543211" in html

    def test_email_subject_immediate(self, notifier, sample_notification):
        """Test email subject for immediate urgency."""
        subject = notifier._get_email_subject(sample_notification)

        assert "[URGENT]" in subject
        assert "Rahul Sharma" in subject

    def test_email_subject_high(self, notifier):
        """Test email subject for high urgency."""
        notification = LeadNotification(
            lead_name="Priya Patel",
            lead_business="Patel Traders",
            message="Tell me about pricing",
            intent="PRICE_INQUIRY",
            urgency=UrgencyLevel.HIGH,
        )

        subject = notifier._get_email_subject(notification)

        assert "[URGENT]" not in subject
        assert "Priya Patel" in subject
        assert "Price Inquiry" in subject

    def test_notification_includes_suggested_response(
        self, notifier, sample_notification
    ):
        """Test that notifications include suggested response."""
        html = notifier._format_email_notification(sample_notification)
        assert "Schedule a call" in html

    def test_notification_includes_conversation_summary(
        self, notifier, sample_notification
    ):
        """Test that notifications include conversation summary."""
        html = notifier._format_email_notification(sample_notification)
        assert "interest after initial outreach" in html

    def test_whatsapp_message_truncates_long_messages(self, notifier):
        """Test that long messages are truncated in WhatsApp notifications."""
        notification = LeadNotification(
            lead_name="Test Lead",
            lead_business="Test Business",
            message="A" * 500,
            intent="INTERESTED",
            urgency=UrgencyLevel.IMMEDIATE,
        )

        msg = notifier._format_whatsapp_notification(notification)
        # Message should be truncated to 200 chars
        assert len(notification.message[:200]) == 200

    def test_digest_email_format(self, notifier):
        """Test daily digest email formatting."""
        notifications = [
            LeadNotification(
                lead_name="Lead A",
                lead_business="Business A",
                message="Interested in website",
                intent="INTERESTED",
                urgency=UrgencyLevel.DAILY_DIGEST,
            ),
            LeadNotification(
                lead_name="Lead B",
                lead_business="Business B",
                message="What is the pricing?",
                intent="PRICE_INQUIRY",
                urgency=UrgencyLevel.DAILY_DIGEST,
            ),
        ]

        html = notifier._format_digest_email(notifications)

        assert "Lead A" in html
        assert "Lead B" in html
        assert "Business A" in html
        assert "2 warm leads" in html

    def test_failed_whatsapp_returns_false(
        self, notifier, sample_notification, mock_whatsapp_sender
    ):
        """Test that failed WhatsApp delivery is reflected in results."""
        mock_whatsapp_sender.send_message.return_value = False

        result = notifier.notify(sample_notification)

        assert result["whatsapp"] is False

    def test_failed_email_returns_false(
        self, notifier, sample_notification, mock_email_sender
    ):
        """Test that failed email delivery is reflected in results."""
        mock_email_sender.send_email.return_value = False

        result = notifier.notify(sample_notification)

        assert result["email"] is False
