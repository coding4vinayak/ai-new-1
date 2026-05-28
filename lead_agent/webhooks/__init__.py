"""Webhook listener module for incoming email and WhatsApp messages."""

from lead_agent.webhooks.listener import create_app

__all__ = ["create_app"]
