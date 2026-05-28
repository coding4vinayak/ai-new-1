"""Tests for the intelligence module: intent classification and auto-response."""

import json
from unittest.mock import MagicMock, patch

import pytest

from lead_agent.intelligence.auto_responder import AutoResponder
from lead_agent.intelligence.conversation_manager import (
    ConversationManager,
    ConversationState,
)
from lead_agent.intelligence.intent_classifier import (
    Action,
    ClassificationResult,
    Intent,
    IntentClassifier,
)


@pytest.fixture
def mock_settings():
    """Create mock settings for testing."""
    settings = MagicMock()
    settings.openai_api_key = "test-api-key"
    settings.business_name = "ABEtworks"
    settings.business_services = "website building,CRM,digital marketing,AI tools"
    return settings


@pytest.fixture
def classifier(mock_settings):
    """Create an IntentClassifier instance with mock settings."""
    return IntentClassifier(settings=mock_settings)


@pytest.fixture
def responder(mock_settings):
    """Create an AutoResponder instance with mock settings."""
    return AutoResponder(settings=mock_settings)


@pytest.fixture
def manager(mock_settings):
    """Create a ConversationManager instance with mocked components."""
    c = IntentClassifier(settings=mock_settings)
    r = AutoResponder(settings=mock_settings)
    return ConversationManager(classifier=c, responder=r)


# ----- Intent Classifier Tests -----


class TestIntentClassifier:
    """Tests for IntentClassifier."""

    def test_classify_interested_with_llm(self, classifier):
        """Test LLM classification returns INTERESTED intent."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            {
                "intent": "INTERESTED",
                "confidence": 0.95,
                "reasoning": "Lead expresses clear interest",
            }
        )

        with patch.object(classifier, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = classifier.classify("Yes, I'm interested in your services!")

        assert result.intent == Intent.INTERESTED
        assert result.confidence == 0.95
        assert result.action == Action.NOTIFY_OWNER

    def test_classify_not_interested_with_llm(self, classifier):
        """Test LLM classification returns NOT_INTERESTED intent."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            {
                "intent": "NOT_INTERESTED",
                "confidence": 0.88,
                "reasoning": "Lead declines the offer",
            }
        )

        with patch.object(classifier, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = classifier.classify("No thanks, not interested.")

        assert result.intent == Intent.NOT_INTERESTED
        assert result.confidence == 0.88
        assert result.action == Action.MARK_COLD

    def test_classify_asking_question_with_llm(self, classifier):
        """Test LLM classification returns ASKING_QUESTION intent."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            {
                "intent": "ASKING_QUESTION",
                "confidence": 0.92,
                "reasoning": "Lead is asking about services",
            }
        )

        with patch.object(classifier, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = classifier.classify("What services do you provide?")

        assert result.intent == Intent.ASKING_QUESTION
        assert result.confidence == 0.92
        assert result.action == Action.AUTO_REPLY

    def test_classify_price_inquiry_with_llm(self, classifier):
        """Test LLM classification returns PRICE_INQUIRY intent."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            {
                "intent": "PRICE_INQUIRY",
                "confidence": 0.90,
                "reasoning": "Lead asks about pricing",
            }
        )

        with patch.object(classifier, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = classifier.classify("How much does a website cost?")

        assert result.intent == Intent.PRICE_INQUIRY
        assert result.confidence == 0.90
        assert result.action == Action.AUTO_REPLY

    def test_classify_schedule_meeting_with_llm(self, classifier):
        """Test LLM classification returns SCHEDULE_MEETING intent."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            {
                "intent": "SCHEDULE_MEETING",
                "confidence": 0.93,
                "reasoning": "Lead wants to schedule a call",
            }
        )

        with patch.object(classifier, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = classifier.classify("Can we schedule a call tomorrow?")

        assert result.intent == Intent.SCHEDULE_MEETING
        assert result.confidence == 0.93
        assert result.action == Action.NOTIFY_OWNER

    def test_classify_spam_with_llm(self, classifier):
        """Test LLM classification returns SPAM intent."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            {
                "intent": "SPAM",
                "confidence": 0.97,
                "reasoning": "Message is clearly spam",
            }
        )

        with patch.object(classifier, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = classifier.classify(
                "Congratulations! You won the lottery! Click here!"
            )

        assert result.intent == Intent.SPAM
        assert result.action == Action.IGNORE

    def test_keyword_fallback_interested(self, classifier):
        """Test keyword fallback correctly identifies INTERESTED."""
        result = classifier._classify_with_keywords(
            "Yes I'm interested, tell me more about your services"
        )
        assert result.intent == Intent.INTERESTED
        assert result.action == Action.NOTIFY_OWNER
        assert "Keyword-based fallback" in result.reasoning

    def test_keyword_fallback_not_interested(self, classifier):
        """Test keyword fallback correctly identifies NOT_INTERESTED."""
        result = classifier._classify_with_keywords(
            "Not interested, please stop contacting me"
        )
        assert result.intent == Intent.NOT_INTERESTED
        assert result.action == Action.MARK_COLD

    def test_keyword_fallback_price_inquiry(self, classifier):
        """Test keyword fallback correctly identifies PRICE_INQUIRY."""
        result = classifier._classify_with_keywords(
            "Please share your pricing and cost estimate for a website"
        )
        assert result.intent == Intent.PRICE_INQUIRY
        assert result.action == Action.AUTO_REPLY

    def test_keyword_fallback_schedule_meeting(self, classifier):
        """Test keyword fallback correctly identifies SCHEDULE_MEETING."""
        result = classifier._classify_with_keywords(
            "Can I schedule a meeting to discuss further?"
        )
        assert result.intent == Intent.SCHEDULE_MEETING
        assert result.action == Action.NOTIFY_OWNER

    def test_keyword_fallback_greeting(self, classifier):
        """Test keyword fallback correctly identifies GREETING."""
        result = classifier._classify_with_keywords("Hello!")
        assert result.intent == Intent.GREETING
        assert result.action == Action.AUTO_REPLY

    def test_keyword_fallback_spam(self, classifier):
        """Test keyword fallback correctly identifies SPAM."""
        result = classifier._classify_with_keywords(
            "Congratulations! You won a free lottery prize money!"
        )
        assert result.intent == Intent.SPAM
        assert result.action == Action.IGNORE

    def test_fallback_on_api_error(self, classifier):
        """Test that API errors trigger keyword fallback."""
        with patch.object(
            classifier, "_get_client", side_effect=Exception("API Error")
        ):
            result = classifier.classify("I'm interested in your CRM services")

        assert result.intent == Intent.INTERESTED
        assert "Keyword-based fallback" in result.reasoning

    def test_classification_result_has_confidence(self, classifier):
        """Test that classification results include confidence scores."""
        result = classifier._classify_with_keywords("Tell me more about pricing")
        assert 0 < result.confidence <= 1.0

    def test_intent_action_mapping_complete(self):
        """Test all intents have a corresponding action."""
        from lead_agent.intelligence.intent_classifier import INTENT_ACTION_MAP

        for intent in Intent:
            assert intent in INTENT_ACTION_MAP


# ----- Auto Responder Tests -----


class TestAutoResponder:
    """Tests for AutoResponder."""

    def test_generate_response_with_llm(self, responder):
        """Test LLM-based response generation."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = (
            "Thank you for your interest! ABEtworks offers comprehensive "
            "website building services starting from INR 15,000. "
            "Would you like to schedule a call to discuss your requirements?"
        )

        with patch.object(responder, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            result = responder.generate_response(
                message="What website services do you offer?",
                warmth="formal",
                lead_name="Rahul",
            )

        assert "ABEtworks" in result
        assert "website" in result.lower()

    def test_generate_response_fallback(self, responder):
        """Test fallback response when API is unavailable."""
        with patch.object(
            responder, "_get_client", side_effect=Exception("API Error")
        ):
            result = responder.generate_response(
                message="Tell me about your website services",
                warmth="formal",
                lead_name="Priya",
            )

        assert "Priya" in result
        assert "ABEtworks" in result
        assert "schedule" in result.lower() or "call" in result.lower()

    def test_fallback_includes_knowledge_base_info(self, responder):
        """Test fallback response references service information."""
        with patch.object(
            responder, "_get_client", side_effect=Exception("API Error")
        ):
            result = responder.generate_response(
                message="What is the cost of digital marketing?",
                warmth="friendly",
            )

        assert "ABEtworks" in result

    def test_warmth_formal_tone(self, responder):
        """Test that formal warmth uses appropriate system prompt."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Professional response here."

        with patch.object(responder, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            responder.generate_response(
                message="Hi there",
                warmth="formal",
            )

            # Check that the system prompt uses formal tone
            call_args = (
                mock_client.return_value.chat.completions.create.call_args
            )
            system_msg = call_args[1]["messages"][0]["content"]
            assert "professional and courteous" in system_msg

    def test_warmth_friendly_tone(self, responder):
        """Test that friendly warmth uses appropriate system prompt."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Friendly response here."

        with patch.object(responder, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            responder.generate_response(
                message="Hi again!",
                warmth="friendly",
            )

            call_args = (
                mock_client.return_value.chat.completions.create.call_args
            )
            system_msg = call_args[1]["messages"][0]["content"]
            assert "friendly" in system_msg

    def test_lead_name_included_in_prompt(self, responder):
        """Test that lead name is passed to the LLM."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Response here."

        with patch.object(responder, "_get_client") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = (
                mock_response
            )
            responder.generate_response(
                message="Hello",
                warmth="formal",
                lead_name="Amit",
            )

            call_args = (
                mock_client.return_value.chat.completions.create.call_args
            )
            user_msg = call_args[1]["messages"][1]["content"]
            assert "Amit" in user_msg


# ----- Conversation Manager Tests -----


class TestConversationManager:
    """Tests for ConversationManager."""

    def test_process_message_creates_conversation(self, manager):
        """Test that processing a message creates a new conversation."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.GREETING,
                confidence=0.9,
                action=Action.AUTO_REPLY,
            ),
        ), patch.object(
            manager.responder, "generate_response", return_value="Hello there!"
        ):
            result = manager.process_message(
                lead_id=1, message="Hi!", lead_name="Test Lead"
            )

        assert result["classification"].intent == Intent.GREETING
        assert result["action"] == Action.AUTO_REPLY
        assert result["response"] == "Hello there!"
        assert result["should_notify_owner"] is False

    def test_process_interested_notifies_owner(self, manager):
        """Test that INTERESTED intent triggers owner notification flag."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.INTERESTED,
                confidence=0.95,
                action=Action.NOTIFY_OWNER,
            ),
        ):
            result = manager.process_message(
                lead_id=2, message="I want to use your services"
            )

        assert result["should_notify_owner"] is True
        assert result["action"] == Action.NOTIFY_OWNER
        assert result["response"] is None  # No auto-reply for notify_owner

    def test_state_transitions_new_to_warming(self, manager):
        """Test state transition from NEW to WARMING on greeting."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.GREETING,
                confidence=0.8,
                action=Action.AUTO_REPLY,
            ),
        ), patch.object(
            manager.responder, "generate_response", return_value="Hi!"
        ):
            result = manager.process_message(lead_id=3, message="Hello")

        assert result["old_state"] == ConversationState.NEW
        assert result["new_state"] == ConversationState.WARMING

    def test_state_transitions_warming_to_engaged(self, manager):
        """Test state transition from WARMING to ENGAGED on interest."""
        # First message to move to WARMING
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.GREETING,
                confidence=0.8,
                action=Action.AUTO_REPLY,
            ),
        ), patch.object(
            manager.responder, "generate_response", return_value="Hi!"
        ):
            manager.process_message(lead_id=4, message="Hello")

        # Second message to move to ENGAGED
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.INTERESTED,
                confidence=0.9,
                action=Action.NOTIFY_OWNER,
            ),
        ):
            result = manager.process_message(
                lead_id=4, message="I'm interested!"
            )

        assert result["old_state"] == ConversationState.WARMING
        assert result["new_state"] == ConversationState.ENGAGED

    def test_state_transitions_to_hot_on_schedule(self, manager):
        """Test state transition to HOT on SCHEDULE_MEETING."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.SCHEDULE_MEETING,
                confidence=0.95,
                action=Action.NOTIFY_OWNER,
            ),
        ):
            result = manager.process_message(
                lead_id=5, message="Can we schedule a call?"
            )

        assert result["new_state"] == ConversationState.HOT

    def test_state_transitions_to_cold_on_not_interested(self, manager):
        """Test state transition to COLD on NOT_INTERESTED."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.NOT_INTERESTED,
                confidence=0.88,
                action=Action.MARK_COLD,
            ),
        ):
            result = manager.process_message(
                lead_id=6, message="No thanks, not interested"
            )

        assert result["new_state"] == ConversationState.COLD

    def test_conversation_history_tracking(self, manager):
        """Test that messages are tracked in conversation history."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.ASKING_QUESTION,
                confidence=0.9,
                action=Action.AUTO_REPLY,
            ),
        ), patch.object(
            manager.responder,
            "generate_response",
            return_value="Here is the info.",
        ):
            manager.process_message(lead_id=7, message="What do you offer?")

        history = manager.get_conversation_history(7)
        assert len(history) == 2  # inbound + outbound
        assert history[0].direction == "inbound"
        assert history[0].content == "What do you offer?"
        assert history[1].direction == "outbound"
        assert history[1].content == "Here is the info."

    def test_get_lead_status(self, manager):
        """Test getting the current lead status."""
        assert manager.get_lead_status(99) is None

        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.GREETING,
                confidence=0.8,
                action=Action.AUTO_REPLY,
            ),
        ), patch.object(
            manager.responder, "generate_response", return_value="Hi!"
        ):
            manager.process_message(lead_id=8, message="Hey!")

        assert manager.get_lead_status(8) == ConversationState.WARMING

    def test_mark_converted(self, manager):
        """Test marking a conversation as converted."""
        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.INTERESTED,
                confidence=0.95,
                action=Action.NOTIFY_OWNER,
            ),
        ):
            manager.process_message(lead_id=9, message="Let's go ahead")

        manager.mark_converted(9)
        assert manager.get_lead_status(9) == ConversationState.CONVERTED

    def test_warmth_changes_with_interaction_count(self, manager):
        """Test warmth parameter changes after first interaction."""
        responses = []

        def capture_response(*args, **kwargs):
            responses.append(kwargs.get("warmth", args[1] if len(args) > 1 else None))
            return "Response"

        with patch.object(
            manager.classifier,
            "classify",
            return_value=ClassificationResult(
                intent=Intent.ASKING_QUESTION,
                confidence=0.9,
                action=Action.AUTO_REPLY,
            ),
        ), patch.object(
            manager.responder,
            "generate_response",
            side_effect=capture_response,
        ):
            manager.process_message(lead_id=10, message="First question")
            manager.process_message(lead_id=10, message="Second question")

        assert responses[0] == "formal"
        assert responses[1] == "friendly"
