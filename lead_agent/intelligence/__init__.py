"""Intelligence module for intent classification and auto-response generation."""

from lead_agent.intelligence.auto_responder import AutoResponder
from lead_agent.intelligence.conversation_manager import ConversationManager
from lead_agent.intelligence.intent_classifier import IntentClassifier

__all__ = ["IntentClassifier", "AutoResponder", "ConversationManager"]
