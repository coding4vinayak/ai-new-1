"""WhatsApp messaging module using Twilio API."""

import logging
import time
from pathlib import Path
from typing import Dict, List, Optional

from jinja2 import Environment, FileSystemLoader
from twilio.rest import Client

from lead_agent.config import Settings
from lead_agent.database.store import LeadStore

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"


class WhatsAppSender:
    """Sends personalized WhatsApp messages using Twilio API."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        store: Optional[LeadStore] = None,
        templates_dir: Optional[Path] = None,
    ):
        self.settings = settings or Settings()
        self.store = store
        self._templates_dir = templates_dir or TEMPLATES_DIR
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(self._templates_dir / "whatsapp")),
            autoescape=False,
        )
        self._client: Optional[Client] = None
        self._rate_limit_delay = 1.5  # seconds between messages

    def _get_client(self) -> Client:
        """Get or create the Twilio client."""
        if self._client is None:
            self._client = Client(
                self.settings.twilio_account_sid,
                self.settings.twilio_auth_token,
            )
        return self._client

    def render_template(
        self, template_name: str, context: Dict[str, str]
    ) -> str:
        """Render a Jinja2 WhatsApp template with the given context."""
        template = self._jinja_env.get_template(template_name)
        return template.render(**context)

    def send_message(
        self,
        to_phone: str,
        body: str,
        media_url: Optional[str] = None,
        lead_id: Optional[int] = None,
    ) -> bool:
        """Send a single WhatsApp message.

        Args:
            to_phone: Recipient phone number (with country code).
            body: Message text content.
            media_url: Optional URL to media attachment.
            lead_id: Optional lead ID for tracking in the database.

        Returns:
            True if message was sent successfully, False otherwise.
        """
        try:
            client = self._get_client()
            kwargs = {
                "from_": self.settings.twilio_whatsapp_from,
                "to": f"whatsapp:{to_phone}",
                "body": body,
            }
            if media_url:
                kwargs["media_url"] = [media_url]

            message = client.messages.create(**kwargs)
            logger.info(
                f"WhatsApp message sent to {to_phone}, SID: {message.sid}"
            )

            if self.store and lead_id:
                self.store.add_interaction(
                    lead_id=lead_id,
                    channel="whatsapp",
                    direction="outbound",
                    message=body[:200],
                    intent="outreach",
                )
            return True
        except Exception as e:
            logger.error(f"Failed to send WhatsApp to {to_phone}: {e}")
            return False

    def send_bulk(
        self,
        recipients: List[Dict[str, str]],
        template_name: str,
    ) -> Dict[str, bool]:
        """Send bulk WhatsApp messages with rate limiting.

        Args:
            recipients: List of dicts with 'phone', 'lead_id', and template context.
            template_name: Name of the Jinja2 template file.

        Returns:
            Dict mapping phone numbers to send success/failure.
        """
        results: Dict[str, bool] = {}

        for i, recipient in enumerate(recipients):
            phone = recipient["phone"]
            lead_id = recipient.get("lead_id")
            media_url = recipient.get("media_url")
            context = {
                k: v
                for k, v in recipient.items()
                if k not in ("phone", "lead_id", "media_url")
            }

            body = self.render_template(template_name, context)
            success = self.send_message(
                to_phone=phone,
                body=body,
                media_url=media_url,
                lead_id=int(lead_id) if lead_id else None,
            )
            results[phone] = success

            # Rate limiting: delay between sends (except after the last one)
            if i < len(recipients) - 1:
                time.sleep(self._rate_limit_delay)

        return results
