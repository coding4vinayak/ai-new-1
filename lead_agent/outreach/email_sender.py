"""Email sending module using SMTP with Jinja2 templates."""

import logging
import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Dict, List, Optional

from jinja2 import Environment, FileSystemLoader

from lead_agent.config import Settings
from lead_agent.database.store import LeadStore

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"


class EmailSender:
    """Sends personalized emails using SMTP and Jinja2 templates."""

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
            loader=FileSystemLoader(str(self._templates_dir / "email")),
            autoescape=True,
        )
        self._rate_limit_delay = 2.0  # seconds between emails
        self._max_retries = 3
        self._retry_delay = 5.0  # seconds between retries

    def _connect(self) -> smtplib.SMTP:
        """Create and return an authenticated SMTP connection."""
        server = smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port)
        server.starttls()
        server.login(self.settings.smtp_user, self.settings.smtp_password)
        return server

    def render_template(
        self, template_name: str, context: Dict[str, str]
    ) -> str:
        """Render a Jinja2 email template with the given context."""
        template = self._jinja_env.get_template(template_name)
        return template.render(**context)

    def send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        plain_body: Optional[str] = None,
        lead_id: Optional[int] = None,
    ) -> bool:
        """Send a single email with retry logic.

        Args:
            to_email: Recipient email address.
            subject: Email subject line.
            html_body: HTML content of the email.
            plain_body: Optional plain text fallback.
            lead_id: Optional lead ID for tracking in the database.

        Returns:
            True if email was sent successfully, False otherwise.
        """
        msg = MIMEMultipart("alternative")
        msg["From"] = self.settings.sender_email
        msg["To"] = to_email
        msg["Subject"] = subject

        if plain_body:
            msg.attach(MIMEText(plain_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        for attempt in range(1, self._max_retries + 1):
            try:
                server = self._connect()
                server.sendmail(
                    self.settings.sender_email, to_email, msg.as_string()
                )
                server.quit()
                logger.info(f"Email sent to {to_email} (attempt {attempt})")

                if self.store and lead_id:
                    self.store.add_interaction(
                        lead_id=lead_id,
                        channel="email",
                        direction="outbound",
                        message=subject,
                        intent="outreach",
                    )
                return True
            except smtplib.SMTPException as e:
                logger.warning(
                    f"Failed to send email to {to_email} "
                    f"(attempt {attempt}/{self._max_retries}): {e}"
                )
                if attempt < self._max_retries:
                    time.sleep(self._retry_delay)

        logger.error(f"All retries exhausted for {to_email}")
        return False

    def send_bulk(
        self,
        recipients: List[Dict[str, str]],
        template_name: str,
        subject: str,
    ) -> Dict[str, bool]:
        """Send bulk emails with rate limiting.

        Args:
            recipients: List of dicts with 'email', 'lead_id', and template context.
            template_name: Name of the Jinja2 template file.
            subject: Email subject line.

        Returns:
            Dict mapping email addresses to send success/failure.
        """
        results: Dict[str, bool] = {}

        for i, recipient in enumerate(recipients):
            email = recipient["email"]
            lead_id = recipient.get("lead_id")
            context = {k: v for k, v in recipient.items() if k not in ("email", "lead_id")}

            html_body = self.render_template(template_name, context)
            success = self.send_email(
                to_email=email,
                subject=subject,
                html_body=html_body,
                lead_id=int(lead_id) if lead_id else None,
            )
            results[email] = success

            # Rate limiting: delay between sends (except after the last one)
            if i < len(recipients) - 1:
                time.sleep(self._rate_limit_delay)

        return results
