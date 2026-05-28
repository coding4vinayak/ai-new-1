"""Message personalization based on lead enrichment data."""

import json
import logging
from typing import Any, Dict, Optional

from lead_agent.config import Settings
from lead_agent.database.models import Lead

logger = logging.getLogger(__name__)

# Service recommendations based on business category
CATEGORY_SERVICES = {
    "restaurant": ["online ordering website", "Google Business optimization", "social media marketing"],
    "retail": ["e-commerce website", "digital storefront", "online catalog"],
    "salon": ["booking website", "appointment scheduling system", "social media presence"],
    "gym": ["membership management website", "online class booking", "fitness app integration"],
    "clinic": ["patient portal website", "online appointment booking", "telemedicine setup"],
    "hotel": ["booking website", "online reservation system", "travel portal listing"],
    "education": ["course management website", "online learning platform", "student portal"],
    "real_estate": ["property listing website", "virtual tour setup", "lead capture system"],
    "default": ["professional website", "digital marketing", "online presence setup"],
}

# Pain points based on lead data
PAIN_POINTS = {
    "no_website": "We noticed your business does not have a website yet. In today's digital world, an online presence is essential to reach new customers.",
    "outdated_design": "Your current website could benefit from a modern redesign to better attract and convert visitors into customers.",
    "no_social_media": "Having active social media profiles helps customers find and trust your business more easily.",
    "no_online_presence": "Establishing a strong online presence can help you reach hundreds of potential customers who are searching for services like yours.",
}


class MessagePersonalizer:
    """Personalizes outreach messages based on lead enrichment data."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()

    def _parse_enrichment(self, lead: Lead) -> Dict[str, Any]:
        """Parse enrichment_data JSON from a lead."""
        if not lead.enrichment_data:
            return {}
        try:
            return json.loads(lead.enrichment_data)
        except (json.JSONDecodeError, TypeError):
            logger.warning(f"Could not parse enrichment data for lead {lead.id}")
            return {}

    def _get_pain_points(self, enrichment: Dict[str, Any]) -> str:
        """Determine relevant pain points based on enrichment data."""
        has_website = enrichment.get("has_website", False)
        has_social = enrichment.get("has_social_media", False)
        website_quality = enrichment.get("website_quality", "")

        if not has_website:
            return PAIN_POINTS["no_website"]
        elif website_quality == "outdated":
            return PAIN_POINTS["outdated_design"]
        elif not has_social:
            return PAIN_POINTS["no_social_media"]
        else:
            return PAIN_POINTS["no_online_presence"]

    def _get_service_offerings(self, category: Optional[str]) -> str:
        """Get relevant service offerings based on business category."""
        if category and category.lower() in CATEGORY_SERVICES:
            services = CATEGORY_SERVICES[category.lower()]
        else:
            services = CATEGORY_SERVICES["default"]
        return ", ".join(services)

    def personalize(self, lead: Lead, extra_context: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """Generate personalized template context for a lead.

        Args:
            lead: The Lead model instance.
            extra_context: Optional additional context variables.

        Returns:
            Dict of template variables for rendering.
        """
        enrichment = self._parse_enrichment(lead)

        # Extract owner name from enrichment or fall back to business name
        owner_name = enrichment.get("owner_name", lead.business_name)
        city = enrichment.get("city", "your area")

        context = {
            "business_name": lead.business_name,
            "owner_name": owner_name,
            "category": lead.category or "business",
            "city": city,
            "pain_point": self._get_pain_points(enrichment),
            "service_offering": self._get_service_offerings(lead.category),
            "sender_name": self.settings.business_name,
            "sender_services": ", ".join(self.settings.services_list),
            "sender_email": self.settings.sender_email or "hello@abetworks.in",
            "sender_phone": self.settings.owner_phone or "+91-XXXXXXXXXX",
        }

        if extra_context:
            context.update(extra_context)

        return context
