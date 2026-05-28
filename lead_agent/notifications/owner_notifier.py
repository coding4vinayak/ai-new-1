"""Owner notification system for hot lead alerts."""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from lead_agent.config import Settings
from lead_agent.outreach.email_sender import EmailSender
from lead_agent.outreach.whatsapp_sender import WhatsAppSender

logger = logging.getLogger(__name__)


class UrgencyLevel(str, Enum):
    """Urgency levels for owner notifications."""

    IMMEDIATE = "immediate"
    HIGH = "high"
    DAILY_DIGEST = "daily_digest"


@dataclass
class LeadNotification:
    """Data for a lead notification to the owner."""

    lead_name: str
    lead_business: str
    lead_phone: Optional[str] = None
    lead_email: Optional[str] = None
    message: str = ""
    intent: str = ""
    conversation_summary: str = ""
    suggested_response: str = ""
    urgency: UrgencyLevel = UrgencyLevel.HIGH
    timestamp: datetime = field(default_factory=datetime.utcnow)


class OwnerNotifier:
    """Sends notifications to the business owner about hot leads."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        whatsapp_sender: Optional[WhatsAppSender] = None,
        email_sender: Optional[EmailSender] = None,
    ):
        self.settings = settings or Settings()
        self._whatsapp_sender = whatsapp_sender
        self._email_sender = email_sender
        self._digest_queue: List[LeadNotification] = []

    @property
    def whatsapp_sender(self) -> WhatsAppSender:
        """Lazy-initialize WhatsApp sender."""
        if self._whatsapp_sender is None:
            self._whatsapp_sender = WhatsAppSender(settings=self.settings)
        return self._whatsapp_sender

    @property
    def email_sender(self) -> EmailSender:
        """Lazy-initialize email sender."""
        if self._email_sender is None:
            self._email_sender = EmailSender(settings=self.settings)
        return self._email_sender

    def notify(self, notification: LeadNotification) -> Dict[str, bool]:
        """Send notification to owner based on urgency level.

        Args:
            notification: The LeadNotification with lead details and urgency.

        Returns:
            Dict with 'whatsapp' and 'email' keys indicating delivery success.
        """
        if notification.urgency == UrgencyLevel.DAILY_DIGEST:
            self._digest_queue.append(notification)
            logger.info(
                f"Added notification for {notification.lead_name} to daily digest"
            )
            return {"whatsapp": False, "email": False, "queued": True}

        results = {"whatsapp": False, "email": False}

        # For immediate and high urgency, send both WhatsApp and email
        if notification.urgency == UrgencyLevel.IMMEDIATE:
            whatsapp_msg = self._format_whatsapp_notification(notification)
            results["whatsapp"] = self.whatsapp_sender.send_message(
                to_phone=self.settings.owner_phone,
                body=whatsapp_msg,
            )

        # Send email for all non-digest notifications
        email_body = self._format_email_notification(notification)
        results["email"] = self.email_sender.send_email(
            to_email=self.settings.owner_email,
            subject=self._get_email_subject(notification),
            html_body=email_body,
        )

        return results

    def send_daily_digest(self) -> bool:
        """Send accumulated daily digest notifications.

        Returns:
            True if the digest was sent successfully.
        """
        if not self._digest_queue:
            logger.info("No notifications in daily digest queue")
            return True

        email_body = self._format_digest_email(self._digest_queue)
        success = self.email_sender.send_email(
            to_email=self.settings.owner_email,
            subject=f"Daily Lead Digest - {len(self._digest_queue)} warm leads",
            html_body=email_body,
        )

        if success:
            self._digest_queue.clear()

        return success

    def _format_whatsapp_notification(
        self, notification: LeadNotification
    ) -> str:
        """Format a WhatsApp notification message."""
        lines = [
            f"🔥 HOT LEAD ALERT",
            f"",
            f"Name: {notification.lead_name}",
            f"Business: {notification.lead_business}",
        ]

        if notification.lead_phone:
            lines.append(f"Phone: {notification.lead_phone}")
        if notification.lead_email:
            lines.append(f"Email: {notification.lead_email}")

        lines.append(f"")
        lines.append(f"Intent: {notification.intent}")
        lines.append(f"Message: {notification.message[:200]}")

        if notification.conversation_summary:
            lines.append(f"")
            lines.append(f"Summary: {notification.conversation_summary[:200]}")

        if notification.suggested_response:
            lines.append(f"")
            lines.append(
                f"Suggested response: {notification.suggested_response[:200]}"
            )

        return "\n".join(lines)

    def _format_email_notification(
        self, notification: LeadNotification
    ) -> str:
        """Format an email notification in HTML."""
        urgency_color = (
            "#dc3545" if notification.urgency == UrgencyLevel.IMMEDIATE else "#ffc107"
        )

        contact_info = ""
        if notification.lead_phone:
            contact_info += f"<p><strong>Phone:</strong> {notification.lead_phone}</p>"
        if notification.lead_email:
            contact_info += f"<p><strong>Email:</strong> {notification.lead_email}</p>"

        return f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <div style="background-color: {urgency_color}; color: white; padding: 15px; border-radius: 5px 5px 0 0;">
                <h2 style="margin: 0;">Hot Lead Alert</h2>
                <p style="margin: 5px 0 0 0;">Urgency: {notification.urgency.value.upper()}</p>
            </div>
            <div style="border: 1px solid #ddd; padding: 20px; border-radius: 0 0 5px 5px;">
                <h3>{notification.lead_name} - {notification.lead_business}</h3>
                {contact_info}
                <hr>
                <p><strong>Detected Intent:</strong> {notification.intent}</p>
                <p><strong>Their Message:</strong></p>
                <blockquote style="border-left: 3px solid #007bff; padding-left: 10px; color: #555;">
                    {notification.message}
                </blockquote>
                {self._render_conversation_summary(notification.conversation_summary)}
                {self._render_suggested_response(notification.suggested_response)}
                <hr>
                <p style="color: #666; font-size: 12px;">
                    Received at {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
                </p>
            </div>
        </div>
        """

    def _render_conversation_summary(self, summary: str) -> str:
        """Render conversation summary section if available."""
        if not summary:
            return ""
        return f"""
        <p><strong>Conversation Summary:</strong></p>
        <p style="color: #555;">{summary}</p>
        """

    def _render_suggested_response(self, suggested: str) -> str:
        """Render suggested response section if available."""
        if not suggested:
            return ""
        return f"""
        <p><strong>Suggested Response:</strong></p>
        <div style="background-color: #f8f9fa; padding: 10px; border-radius: 5px;">
            {suggested}
        </div>
        """

    def _format_digest_email(
        self, notifications: List[LeadNotification]
    ) -> str:
        """Format the daily digest email."""
        lead_rows = ""
        for n in notifications:
            lead_rows += f"""
            <tr>
                <td style="padding: 8px; border-bottom: 1px solid #ddd;">{n.lead_name}</td>
                <td style="padding: 8px; border-bottom: 1px solid #ddd;">{n.lead_business}</td>
                <td style="padding: 8px; border-bottom: 1px solid #ddd;">{n.intent}</td>
                <td style="padding: 8px; border-bottom: 1px solid #ddd;">{n.message[:80]}</td>
            </tr>
            """

        return f"""
        <div style="font-family: Arial, sans-serif; max-width: 700px; margin: 0 auto;">
            <h2>Daily Lead Digest</h2>
            <p>You have {len(notifications)} warm leads that showed activity today.</p>
            <table style="width: 100%; border-collapse: collapse;">
                <thead>
                    <tr style="background-color: #f8f9fa;">
                        <th style="padding: 8px; text-align: left;">Name</th>
                        <th style="padding: 8px; text-align: left;">Business</th>
                        <th style="padding: 8px; text-align: left;">Intent</th>
                        <th style="padding: 8px; text-align: left;">Message</th>
                    </tr>
                </thead>
                <tbody>
                    {lead_rows}
                </tbody>
            </table>
        </div>
        """

    def _get_email_subject(self, notification: LeadNotification) -> str:
        """Generate email subject based on urgency and lead info."""
        if notification.urgency == UrgencyLevel.IMMEDIATE:
            return (
                f"[URGENT] Hot Lead: {notification.lead_name} "
                f"wants to {notification.intent.lower().replace('_', ' ')}"
            )
        return (
            f"Lead Alert: {notification.lead_name} - "
            f"{notification.intent.replace('_', ' ').title()}"
        )
