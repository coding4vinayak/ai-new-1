"""Conversation management for tracking state and deciding escalation vs auto-reply."""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from lead_agent.intelligence.auto_responder import AutoResponder
from lead_agent.intelligence.intent_classifier import (
    Action,
    ClassificationResult,
    Intent,
    IntentClassifier,
)

logger = logging.getLogger(__name__)


class ConversationState(str, Enum):
    """States a conversation can be in."""

    NEW = "new"
    WARMING = "warming"
    ENGAGED = "engaged"
    HOT = "hot"
    CONVERTED = "converted"
    COLD = "cold"


@dataclass
class Message:
    """A single message in a conversation."""

    content: str
    direction: str  # 'inbound' or 'outbound'
    timestamp: datetime = field(default_factory=datetime.utcnow)
    intent: Optional[Intent] = None


@dataclass
class Conversation:
    """Tracks the full state of a conversation with a lead."""

    lead_id: int
    lead_name: str = ""
    state: ConversationState = ConversationState.NEW
    messages: List[Message] = field(default_factory=list)
    interaction_count: int = 0


# State transitions based on intents
STATE_TRANSITIONS = {
    ConversationState.NEW: {
        Intent.INTERESTED: ConversationState.ENGAGED,
        Intent.ASKING_QUESTION: ConversationState.WARMING,
        Intent.PRICE_INQUIRY: ConversationState.WARMING,
        Intent.GREETING: ConversationState.WARMING,
        Intent.SCHEDULE_MEETING: ConversationState.HOT,
        Intent.NOT_INTERESTED: ConversationState.COLD,
        Intent.COMPLAINT: ConversationState.WARMING,
        Intent.SPAM: ConversationState.COLD,
    },
    ConversationState.WARMING: {
        Intent.INTERESTED: ConversationState.ENGAGED,
        Intent.ASKING_QUESTION: ConversationState.WARMING,
        Intent.PRICE_INQUIRY: ConversationState.ENGAGED,
        Intent.GREETING: ConversationState.WARMING,
        Intent.SCHEDULE_MEETING: ConversationState.HOT,
        Intent.NOT_INTERESTED: ConversationState.COLD,
        Intent.COMPLAINT: ConversationState.WARMING,
        Intent.SPAM: ConversationState.COLD,
    },
    ConversationState.ENGAGED: {
        Intent.INTERESTED: ConversationState.HOT,
        Intent.ASKING_QUESTION: ConversationState.ENGAGED,
        Intent.PRICE_INQUIRY: ConversationState.HOT,
        Intent.GREETING: ConversationState.ENGAGED,
        Intent.SCHEDULE_MEETING: ConversationState.HOT,
        Intent.NOT_INTERESTED: ConversationState.COLD,
        Intent.COMPLAINT: ConversationState.ENGAGED,
        Intent.SPAM: ConversationState.ENGAGED,
    },
    ConversationState.HOT: {
        Intent.INTERESTED: ConversationState.HOT,
        Intent.ASKING_QUESTION: ConversationState.HOT,
        Intent.PRICE_INQUIRY: ConversationState.HOT,
        Intent.GREETING: ConversationState.HOT,
        Intent.SCHEDULE_MEETING: ConversationState.HOT,
        Intent.NOT_INTERESTED: ConversationState.COLD,
        Intent.COMPLAINT: ConversationState.ENGAGED,
        Intent.SPAM: ConversationState.HOT,
    },
    ConversationState.COLD: {
        Intent.INTERESTED: ConversationState.WARMING,
        Intent.ASKING_QUESTION: ConversationState.WARMING,
        Intent.PRICE_INQUIRY: ConversationState.WARMING,
        Intent.GREETING: ConversationState.COLD,
        Intent.SCHEDULE_MEETING: ConversationState.HOT,
        Intent.NOT_INTERESTED: ConversationState.COLD,
        Intent.COMPLAINT: ConversationState.COLD,
        Intent.SPAM: ConversationState.COLD,
    },
    ConversationState.CONVERTED: {
        Intent.INTERESTED: ConversationState.CONVERTED,
        Intent.ASKING_QUESTION: ConversationState.CONVERTED,
        Intent.PRICE_INQUIRY: ConversationState.CONVERTED,
        Intent.GREETING: ConversationState.CONVERTED,
        Intent.SCHEDULE_MEETING: ConversationState.CONVERTED,
        Intent.NOT_INTERESTED: ConversationState.CONVERTED,
        Intent.COMPLAINT: ConversationState.CONVERTED,
        Intent.SPAM: ConversationState.CONVERTED,
    },
}


class ConversationManager:
    """Manages conversations with leads, tracking state and deciding actions.

    Conversation state is kept in-memory for the current process lifetime.
    When a LeadStore is provided, interactions are persisted to the Interaction
    table so that conversation history survives restarts. On first access for a
    lead_id, prior interactions are loaded from the database to reconstruct
    the conversation state.

    NOTE: Campaign scheduling state (CampaignScheduler._campaigns) remains
    in-memory only. This is a known limitation - if the process restarts
    mid-campaign, pending scheduled messages will be lost.
    """

    def __init__(
        self,
        classifier: Optional[IntentClassifier] = None,
        responder: Optional[AutoResponder] = None,
        store: Optional["LeadStore"] = None,
    ):
        self.classifier = classifier or IntentClassifier()
        self.responder = responder or AutoResponder()
        self._store = store
        self._conversations: Dict[int, Conversation] = {}

    def get_or_create_conversation(
        self, lead_id: int, lead_name: str = ""
    ) -> Conversation:
        """Get existing conversation or create a new one for a lead.

        If a store is configured and the conversation is not yet in memory,
        prior interactions are loaded from the database to reconstruct state.

        Args:
            lead_id: The ID of the lead.
            lead_name: Optional name of the lead.

        Returns:
            The Conversation object for this lead.
        """
        if lead_id not in self._conversations:
            conversation = Conversation(lead_id=lead_id, lead_name=lead_name)

            # Rebuild state from persisted interactions if store is available
            if self._store is not None:
                self._rebuild_from_store(conversation)

            self._conversations[lead_id] = conversation
        return self._conversations[lead_id]

    def _rebuild_from_store(self, conversation: Conversation) -> None:
        """Rebuild conversation state from stored interactions.

        Replays stored interactions through the state machine to reconstruct
        the current conversation state.

        Args:
            conversation: The conversation object to populate.
        """
        try:
            interactions = self._store.get_interactions_for_lead(
                conversation.lead_id
            )
        except Exception as e:
            logger.error(
                f"Failed to load interactions for lead {conversation.lead_id}: {e}"
            )
            return

        for interaction in interactions:
            msg = Message(
                content=interaction.message or "",
                direction=interaction.direction,
                timestamp=interaction.created_at,
            )

            # Replay inbound intents through state machine
            if interaction.direction == "inbound" and interaction.intent:
                try:
                    intent = Intent(interaction.intent)
                    msg.intent = intent
                    conversation.state = self._transition_state(
                        conversation.state, intent
                    )
                    conversation.interaction_count += 1
                except (ValueError, KeyError):
                    # Unknown intent value, just record the message
                    conversation.interaction_count += 1

            conversation.messages.append(msg)

    def process_message(
        self, lead_id: int, message: str, lead_name: str = ""
    ) -> Dict:
        """Process an incoming message from a lead.

        Args:
            lead_id: The ID of the lead sending the message.
            message: The text content of the message.
            lead_name: Optional name of the lead.

        Returns:
            Dict with keys: 'classification', 'action', 'response' (if auto-reply),
            'new_state', 'should_notify_owner'.
        """
        conversation = self.get_or_create_conversation(lead_id, lead_name)

        # Classify the intent
        classification = self.classifier.classify(message)

        # Record the message
        msg = Message(
            content=message,
            direction="inbound",
            intent=classification.intent,
        )
        conversation.messages.append(msg)
        conversation.interaction_count += 1

        # Update conversation state
        old_state = conversation.state
        new_state = self._transition_state(conversation.state, classification.intent)
        conversation.state = new_state

        # Determine warmth level for auto-response
        warmth = "friendly" if conversation.interaction_count > 1 else "formal"

        # Build the result
        result = {
            "classification": classification,
            "action": classification.action,
            "new_state": new_state,
            "old_state": old_state,
            "should_notify_owner": classification.action == Action.NOTIFY_OWNER,
            "response": None,
        }

        # Generate auto-reply if appropriate
        if classification.action == Action.AUTO_REPLY:
            response = self.responder.generate_response(
                message=message,
                warmth=warmth,
                lead_name=lead_name or None,
            )
            result["response"] = response

            # Record the outbound response
            outbound_msg = Message(
                content=response,
                direction="outbound",
            )
            conversation.messages.append(outbound_msg)

        return result

    def _transition_state(
        self, current_state: ConversationState, intent: Intent
    ) -> ConversationState:
        """Determine the new conversation state based on current state and intent."""
        transitions = STATE_TRANSITIONS.get(current_state, {})
        return transitions.get(intent, current_state)

    def get_conversation_history(self, lead_id: int) -> List[Message]:
        """Get the full message history for a lead.

        Args:
            lead_id: The ID of the lead.

        Returns:
            List of Message objects in chronological order.
        """
        conversation = self._conversations.get(lead_id)
        if conversation is None:
            return []
        return conversation.messages

    def get_lead_status(self, lead_id: int) -> Optional[ConversationState]:
        """Get the current conversation state for a lead.

        Args:
            lead_id: The ID of the lead.

        Returns:
            The current ConversationState, or None if no conversation exists.
        """
        conversation = self._conversations.get(lead_id)
        if conversation is None:
            return None
        return conversation.state

    def mark_converted(self, lead_id: int) -> None:
        """Mark a lead's conversation as converted.

        Args:
            lead_id: The ID of the lead.
        """
        conversation = self._conversations.get(lead_id)
        if conversation is not None:
            conversation.state = ConversationState.CONVERTED
