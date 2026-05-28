"""Intent classification using OpenAI API with keyword-based fallback."""

import json
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from openai import OpenAI

from lead_agent.config import Settings

logger = logging.getLogger(__name__)


class Intent(str, Enum):
    """Possible intents for incoming messages."""

    INTERESTED = "INTERESTED"
    ASKING_QUESTION = "ASKING_QUESTION"
    NOT_INTERESTED = "NOT_INTERESTED"
    SPAM = "SPAM"
    GREETING = "GREETING"
    COMPLAINT = "COMPLAINT"
    PRICE_INQUIRY = "PRICE_INQUIRY"
    SCHEDULE_MEETING = "SCHEDULE_MEETING"


class Action(str, Enum):
    """Actions to take based on intent classification."""

    NOTIFY_OWNER = "notify_owner"
    AUTO_REPLY = "auto_reply"
    IGNORE = "ignore"
    MARK_COLD = "mark_cold"


# Mapping from intent to recommended action
INTENT_ACTION_MAP = {
    Intent.INTERESTED: Action.NOTIFY_OWNER,
    Intent.SCHEDULE_MEETING: Action.NOTIFY_OWNER,
    Intent.ASKING_QUESTION: Action.AUTO_REPLY,
    Intent.GREETING: Action.AUTO_REPLY,
    Intent.PRICE_INQUIRY: Action.AUTO_REPLY,
    Intent.COMPLAINT: Action.NOTIFY_OWNER,
    Intent.SPAM: Action.IGNORE,
    Intent.NOT_INTERESTED: Action.MARK_COLD,
}


@dataclass
class ClassificationResult:
    """Result of intent classification."""

    intent: Intent
    confidence: float
    action: Action
    reasoning: str = ""


class IntentClassifier:
    """Classifies incoming messages into intents using OpenAI API."""

    SYSTEM_PROMPT = (
        "You are an intent classifier for a business lead management system. "
        "Classify the following message from a potential lead into one of these intents:\n"
        "- INTERESTED: The lead expresses interest in services or wants to proceed\n"
        "- ASKING_QUESTION: The lead is asking a question about services or the company\n"
        "- NOT_INTERESTED: The lead declines or says they are not interested\n"
        "- SPAM: The message is spam or irrelevant\n"
        "- GREETING: A simple greeting or acknowledgment\n"
        "- COMPLAINT: The lead is complaining about something\n"
        "- PRICE_INQUIRY: The lead is asking about pricing or costs\n"
        "- SCHEDULE_MEETING: The lead wants to schedule a call or meeting\n\n"
        "Respond with a JSON object containing:\n"
        '- "intent": one of the intent values above\n'
        '- "confidence": a float between 0 and 1\n'
        '- "reasoning": brief explanation of classification\n'
    )

    # Keyword patterns for fallback classification
    KEYWORD_PATTERNS = {
        Intent.INTERESTED: [
            "interested", "yes", "tell me more", "sounds good", "i want",
            "sign me up", "let's do it", "go ahead", "proceed", "love to",
        ],
        Intent.NOT_INTERESTED: [
            "not interested", "no thanks", "no thank you", "stop", "unsubscribe",
            "don't contact", "remove me", "not for me", "pass",
        ],
        Intent.PRICE_INQUIRY: [
            "price", "cost", "how much", "pricing", "rate", "charges",
            "budget", "quote", "estimate", "fees",
        ],
        Intent.SCHEDULE_MEETING: [
            "meeting", "schedule", "call", "appointment", "discuss",
            "available", "free time", "book a", "slot",
        ],
        Intent.GREETING: [
            "hi", "hello", "hey", "good morning", "good evening",
            "thanks", "thank you", "ok", "okay",
        ],
        Intent.ASKING_QUESTION: [
            "what", "how", "when", "where", "which", "can you",
            "do you", "is there", "tell me about", "?",
        ],
        Intent.COMPLAINT: [
            "complaint", "unhappy", "disappointed", "terrible", "worst",
            "bad experience", "issue", "problem", "frustrated",
        ],
        Intent.SPAM: [
            "win", "lottery", "free money", "click here", "congratulations",
            "selected", "prize", "offer expires",
        ],
    }

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()
        self._client: Optional[OpenAI] = None

    def _get_client(self) -> OpenAI:
        """Get or create the OpenAI client."""
        if self._client is None:
            self._client = OpenAI(api_key=self.settings.openai_api_key)
        return self._client

    def classify(self, message: str) -> ClassificationResult:
        """Classify a message intent using OpenAI API with keyword fallback.

        Args:
            message: The incoming message text to classify.

        Returns:
            ClassificationResult with intent, confidence, action, and reasoning.
        """
        try:
            return self._classify_with_llm(message)
        except Exception as e:
            logger.warning(f"LLM classification failed, using fallback: {e}")
            return self._classify_with_keywords(message)

    def _classify_with_llm(self, message: str) -> ClassificationResult:
        """Classify using OpenAI API."""
        client = self._get_client()
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            temperature=0.1,
            max_tokens=200,
        )

        content = response.choices[0].message.content or ""
        result = json.loads(content)

        intent = Intent(result["intent"])
        confidence = float(result["confidence"])
        reasoning = result.get("reasoning", "")

        return ClassificationResult(
            intent=intent,
            confidence=confidence,
            action=INTENT_ACTION_MAP[intent],
            reasoning=reasoning,
        )

    def _classify_with_keywords(self, message: str) -> ClassificationResult:
        """Fallback keyword-based classification when API is unavailable."""
        message_lower = message.lower().strip()

        best_intent = Intent.ASKING_QUESTION
        best_score = 0

        for intent, keywords in self.KEYWORD_PATTERNS.items():
            score = sum(1 for kw in keywords if kw in message_lower)
            if score > best_score:
                best_score = score
                best_intent = intent

        # Calculate confidence based on keyword matches
        confidence = min(0.9, 0.3 + (best_score * 0.15))

        return ClassificationResult(
            intent=best_intent,
            confidence=confidence,
            action=INTENT_ACTION_MAP[best_intent],
            reasoning=f"Keyword-based fallback classification (matched {best_score} keywords)",
        )
