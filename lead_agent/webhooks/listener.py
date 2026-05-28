"""Webhook listener for incoming email replies and WhatsApp messages."""

import hashlib
import hmac
import logging
from typing import Optional

from lead_agent.config import Settings
from lead_agent.intelligence.conversation_manager import ConversationManager
from lead_agent.notifications.owner_notifier import (
    LeadNotification,
    OwnerNotifier,
    UrgencyLevel,
)

logger = logging.getLogger(__name__)

# Lazy import to avoid hard dependency on fastapi at module load
_app = None


def create_app(
    settings: Optional[Settings] = None,
    conversation_manager: Optional[ConversationManager] = None,
    owner_notifier: Optional[OwnerNotifier] = None,
):
    """Create and configure the FastAPI webhook application.

    Args:
        settings: Application settings.
        conversation_manager: ConversationManager instance for processing messages.
        owner_notifier: OwnerNotifier instance for hot lead alerts.

    Returns:
        Configured FastAPI application.
    """
    try:
        from fastapi import FastAPI, Request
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

    app = FastAPI(
        title="Lead Agent Webhooks",
        description="Webhook endpoints for incoming email and WhatsApp messages",
        version="0.1.0",
    )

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
        """
        form_data = await request.form()

        sender = form_data.get("From", "")
        body = form_data.get("Body", "")
        message_sid = form_data.get("MessageSid", "")
        account_sid = form_data.get("AccountSid", "")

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

        # Use a hash of the phone as lead_id for conversation tracking
        lead_id = int(hashlib.md5(phone.encode()).hexdigest()[:8], 16)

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
        """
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

        # Use a hash of the email as lead_id
        lead_id = int(hashlib.md5(sender_email.encode()).hexdigest()[:8], 16)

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
