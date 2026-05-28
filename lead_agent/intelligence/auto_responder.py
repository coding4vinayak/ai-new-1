"""Auto-response generation using OpenAI API and the knowledge base."""

import logging
from typing import Optional

from openai import OpenAI

from lead_agent.config import Settings
from lead_agent.knowledge_base import KnowledgeBase

logger = logging.getLogger(__name__)


class AutoResponder:
    """Generates contextual auto-responses using OpenAI API and the knowledge base."""

    SYSTEM_PROMPT_TEMPLATE = (
        "You are a professional business assistant for {business_name}. "
        "Generate a helpful, concise response to the lead's message.\n\n"
        "Guidelines:\n"
        "- Keep responses professional and helpful\n"
        "- For price inquiries, reference general pricing tiers without committing to exact quotes\n"
        "- For service questions, use the provided knowledge base information\n"
        "- Always include a soft call to action (suggest a call, meeting, or next step)\n"
        "- Tone: {tone}\n"
        "- Keep responses under 150 words\n\n"
        "Knowledge base context:\n{knowledge_context}\n"
    )

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()
        self._client: Optional[OpenAI] = None

    def _get_client(self) -> OpenAI:
        """Get or create the OpenAI client."""
        if self._client is None:
            self._client = OpenAI(api_key=self.settings.openai_api_key)
        return self._client

    def generate_response(
        self,
        message: str,
        warmth: str = "formal",
        lead_name: Optional[str] = None,
    ) -> str:
        """Generate a contextual response to a lead's message.

        Args:
            message: The incoming message from the lead.
            warmth: Tone parameter - 'formal' for first contact, 'friendly' for ongoing.
            lead_name: Optional name of the lead for personalization.

        Returns:
            A generated response string.
        """
        knowledge_context = KnowledgeBase.get_relevant_info(message)

        tone = (
            "warm, friendly, and conversational"
            if warmth == "friendly"
            else "professional and courteous"
        )

        system_prompt = self.SYSTEM_PROMPT_TEMPLATE.format(
            business_name=self.settings.business_name,
            tone=tone,
            knowledge_context=knowledge_context,
        )

        user_prompt = message
        if lead_name:
            user_prompt = f"Message from {lead_name}: {message}"

        try:
            return self._generate_with_llm(system_prompt, user_prompt)
        except Exception as e:
            logger.warning(f"LLM response generation failed, using fallback: {e}")
            return self._generate_fallback(message, lead_name)

    def _generate_with_llm(self, system_prompt: str, user_prompt: str) -> str:
        """Generate response using OpenAI API."""
        client = self._get_client()
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
            max_tokens=300,
        )

        return response.choices[0].message.content or ""

    def _generate_fallback(
        self, message: str, lead_name: Optional[str] = None
    ) -> str:
        """Generate a fallback response when the API is unavailable."""
        greeting = f"Hi {lead_name}" if lead_name else "Hi there"
        knowledge_info = KnowledgeBase.get_relevant_info(message)

        return (
            f"{greeting},\n\n"
            f"Thank you for reaching out to {self.settings.business_name}! "
            f"Here is some information that may help:\n\n"
            f"{knowledge_info}\n\n"
            f"Would you like to schedule a quick call to discuss your needs in detail? "
            f"We would be happy to help!"
        )
