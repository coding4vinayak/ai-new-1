"""Webhook listener for incoming email replies and WhatsApp messages."""

import hashlib
import hmac
import logging
from typing import Optional
from urllib.parse import urljoin

from lead_agent.config import Settings
from lead_agent.database.store import LeadStore
from lead_agent.intelligence.conversation_manager import ConversationManager
from lead_agent.notifications.owner_notifier import (
    LeadNotification,
    OwnerNotifier,
    UrgencyLevel,
)

logger = logging.getLogger(__name__)

# Lazy import to avoid hard dependency on fastapi at module load
_app = None


def _validate_twilio_signature(
    auth_token: str, signature: str, url: str, params: dict
) -> bool:
    """Validate a Twilio request signature.

    Args:
        auth_token: Twilio auth token.
        signature: The X-Twilio-Signature header value.
        url: The full URL of the request.
        params: The POST parameters as a dict.

    Returns:
        True if the signature is valid.
    """
    try:
        from twilio.request_validator import RequestValidator

        validator = RequestValidator(auth_token)
        return validator.validate(url, params, signature)
    except ImportError:
        # Fallback: manual HMAC-SHA1 validation
        # Sort params and concatenate key-value pairs
        sorted_params = sorted(params.items())
        data = url + "".join(f"{k}{v}" for k, v in sorted_params)
        expected = hmac.new(
            auth_token.encode("utf-8"),
            data.encode("utf-8"),
            hashlib.sha1,
        ).digest()
        import base64

        expected_b64 = base64.b64encode(expected).decode()
        return hmac.compare_digest(expected_b64, signature)


def create_app(
    settings: Optional[Settings] = None,
    conversation_manager: Optional[ConversationManager] = None,
    owner_notifier: Optional[OwnerNotifier] = None,
    store: Optional[LeadStore] = None,
):
    """Create and configure the FastAPI webhook application.

    Args:
        settings: Application settings.
        conversation_manager: ConversationManager instance for processing messages.
        owner_notifier: OwnerNotifier instance for hot lead alerts.
        store: LeadStore instance for lead lookup/creation.

    Returns:
        Configured FastAPI application.
    """
    try:
        from fastapi import FastAPI, Header, Request
        from fastapi.responses import JSONResponse, PlainTextResponse
    except ImportError:
        raise ImportError(
            "FastAPI is required for the webhook listener. "
            "Install it with: pip install fastapi uvicorn"
        )

    if settings is None:
        settings = Settings()
    if conversation_manager is None:
        conversation_manager = ConversationManager()
    if owner_notifier is None:
        owner_notifier = OwnerNotifier(settings=settings)
    if store is None:
        store = LeadStore(database_url=settings.database_url)

    app = FastAPI(
        title="Lead Agent Webhooks",
        description="Webhook endpoints for incoming email and WhatsApp messages",
        version="0.1.0",
    )

    # Webhook API key for email endpoint authentication.
    # In production this should be set via the WEBHOOK_API_KEY env var.
    webhook_api_key = getattr(settings, "webhook_api_key", "") or ""

    def _resolve_lead_id_by_phone(phone: str) -> int:
        """Look up or create a lead by phone number and return its DB id.

        Args:
            phone: Phone number (without 'whatsapp:' prefix).

        Returns:
            The lead's database ID.
        """
        lead = store.find_lead_by_phone(phone)
        if lead is not None:
            return lead.id
        # Create a minimal lead record for this inbound contact
        new_lead = store.add_lead(
            business_name=f"WhatsApp Lead ({phone})",
            phone=phone,
            source="whatsapp_inbound",
        )
        return new_lead.id

    def _resolve_lead_id_by_email(email: str) -> int:
        """Look up or create a lead by email and return its DB id.

        Args:
            email: Email address.

        Returns:
            The lead's database ID.
        """
        lead = store.find_lead_by_email(email)
        if lead is not None:
            return lead.id
        # Create a minimal lead record for this inbound contact
        new_lead = store.add_lead(
            business_name=f"Email Lead ({email})",
            email=email,
            source="email_inbound",
        )
        return new_lead.id

    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "ok", "service": "lead-agent-webhooks"}

    @app.post("/webhooks/whatsapp")
    async def whatsapp_webhook(request: Request):
        """Handle incoming WhatsApp messages via Twilio webhook.

        Twilio sends POST data with fields:
        - From: sender phone (whatsapp:+91XXXXXXXXXX)
        - Body: message text
        - MessageSid: unique message identifier
        - AccountSid: Twilio account SID

        Validates Twilio X-Twilio-Signature header before processing.
        """
        form_data = await request.form()
        params = dict(form_data)

        # Validate Twilio signature if auth token is configured
        if settings.twilio_auth_token:
            signature = request.headers.get("X-Twilio-Signature", "")
            if not signature:
                logger.warning("Missing X-Twilio-Signature header")
                return PlainTextResponse(
                    content="<Response></Response>",
                    media_type="application/xml",
                    status_code=403,
                )

            # Build the full URL for signature validation
            url = str(request.url)
            try:
                from twilio.request_validator import RequestValidator

                validator = RequestValidator(settings.twilio_auth_token)
                if not validator.validate(url, params, signature):
                    logger.warning("Invalid Twilio signature")
                    return PlainTextResponse(
                        content="<Response></Response>",
                        media_type="application/xml",
                        status_code=403,
                    )
            except ImportError:
                # If twilio package not available, log warning but continue
                logger.warning(
                    "twilio package not installed; skipping signature validation"
                )

        sender = params.get("From", "")
        body = params.get("Body", "")

        logger.info(
            f"Received WhatsApp message from {sender}: {body[:100]}..."
        )

        if not body:
            # Return TwiML empty response
            return PlainTextResponse(
                content="<Response></Response>",
                media_type="application/xml",
            )

        # Extract phone number from WhatsApp format (whatsapp:+91XXXXXXXXXX)
        phone = sender.replace("whatsapp:", "").strip()

        # Resolve to a real database lead_id
        lead_id = _resolve_lead_id_by_phone(phone)

        # Process through conversation manager
        result = conversation_manager.process_message(
            lead_id=lead_id,
            message=body,
            lead_name=phone,
        )

        # If owner should be notified (hot lead)
        if result.get("should_notify_owner"):
            notification = LeadNotification(
                lead_name=phone,
                lead_business="WhatsApp Lead",
                lead_phone=phone,
                message=body,
                intent=str(result["classification"].intent.value),
                urgency=UrgencyLevel.HIGH,
            )
            try:
                owner_notifier.notify(notification)
            except Exception as e:
                logger.error(f"Failed to notify owner: {e}")

        # Persist the interaction in the database
        try:
            store.add_interaction(
                lead_id=lead_id,
                channel="whatsapp",
                direction="inbound",
                message=body,
                intent=result["classification"].intent.value,
            )
            if result.get("response"):
                store.add_interaction(
                    lead_id=lead_id,
                    channel="whatsapp",
                    direction="outbound",
                    message=result["response"],
                )
        except Exception as e:
            logger.error(f"Failed to persist interaction: {e}")

        # Return TwiML response
        twiml_response = "<Response>"
        if result.get("response"):
            # Escape XML characters in response
            safe_response = (
                result["response"]
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            twiml_response += f"<Message>{safe_response}</Message>"
        twiml_response += "</Response>"

        return PlainTextResponse(
            content=twiml_response,
            media_type="application/xml",
        )

    @app.post("/webhooks/email")
    async def email_webhook(request: Request):
        """Handle incoming email replies via webhook (e.g., SendGrid Inbound Parse).

        Expected JSON payload:
        - from: sender email
        - subject: email subject
        - text: plain text body
        - html: HTML body (optional)

        Requires X-Webhook-Key header matching the configured webhook_api_key.
        """
        # Validate API key if configured
        if webhook_api_key:
            provided_key = request.headers.get("X-Webhook-Key", "")
            if not hmac.compare_digest(provided_key, webhook_api_key):
                logger.warning("Invalid or missing X-Webhook-Key header")
                return JSONResponse(
                    status_code=403,
                    content={"error": "Forbidden"},
                )

        try:
            payload = await request.json()
        except Exception:
            return JSONResponse(
                status_code=400,
                content={"error": "Invalid JSON payload"},
            )

        sender_email = payload.get("from", "")
        subject = payload.get("subject", "")
        text_body = payload.get("text", "")

        logger.info(
            f"Received email from {sender_email}: {subject}"
        )

        if not text_body:
            return JSONResponse(
                status_code=200,
                content={"status": "ignored", "reason": "empty body"},
            )

        # Resolve to a real database lead_id
        lead_id = _resolve_lead_id_by_email(sender_email)

        # Process through conversation manager
        result = conversation_manager.process_message(
            lead_id=lead_id,
            message=text_body,
            lead_name=sender_email,
        )

        # Notify owner for hot leads
        if result.get("should_notify_owner"):
            notification = LeadNotification(
                lead_name=sender_email,
                lead_business="Email Lead",
                lead_email=sender_email,
                message=text_body,
                intent=str(result["classification"].intent.value),
                urgency=UrgencyLevel.HIGH,
            )
            try:
                owner_notifier.notify(notification)
            except Exception as e:
                logger.error(f"Failed to notify owner: {e}")

        # Persist the interaction in the database
        try:
            store.add_interaction(
                lead_id=lead_id,
                channel="email",
                direction="inbound",
                message=text_body,
                intent=result["classification"].intent.value,
            )
            if result.get("response"):
                store.add_interaction(
                    lead_id=lead_id,
                    channel="email",
                    direction="outbound",
                    message=result["response"],
                )
        except Exception as e:
            logger.error(f"Failed to persist interaction: {e}")

        return JSONResponse(
            status_code=200,
            content={
                "status": "processed",
                "intent": result["classification"].intent.value,
                "action": result["classification"].action.value,
                "auto_reply_sent": result.get("response") is not None,
            },
        )

    @app.get("/webhooks/whatsapp")
    async def whatsapp_verification(request: Request):
        """Handle Twilio webhook verification (GET request)."""
        return PlainTextResponse(content="OK", status_code=200)

    return app
