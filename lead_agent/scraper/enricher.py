"""Lead enrichment module for assessing lead quality."""

import json
import logging
from dataclasses import dataclass
from typing import Optional

import requests
from bs4 import BeautifulSoup

from lead_agent.scraper.google_maps import ScrapedLead

logger = logging.getLogger(__name__)


@dataclass
class EnrichmentResult:
    """Result of lead enrichment analysis."""

    has_website: bool = False
    website_quality_score: float = 0.0
    has_social_media: bool = False
    needs_score: float = 0.0
    details: str = ""

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "has_website": self.has_website,
            "website_quality_score": self.website_quality_score,
            "has_social_media": self.has_social_media,
            "needs_score": self.needs_score,
            "details": self.details,
        }


class LeadEnricher:
    """Enriches lead data by analyzing their online presence."""

    def __init__(self, timeout: int = 10):
        """Initialize the enricher.

        Args:
            timeout: HTTP request timeout in seconds.
        """
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
        )

    def enrich_lead(self, lead: ScrapedLead) -> EnrichmentResult:
        """Enrich a lead with additional data about their online presence.

        Args:
            lead: ScrapedLead to enrich.

        Returns:
            EnrichmentResult with scored assessment.
        """
        result = EnrichmentResult()

        # Check website
        if lead.website:
            result.has_website = True
            result.website_quality_score = self._assess_website_quality(lead.website)
        else:
            result.has_website = False
            result.website_quality_score = 0.0

        # Calculate needs score
        result.needs_score = self._calculate_needs_score(lead, result)

        # Build details summary
        result.details = self._build_details(lead, result)

        return result

    def _assess_website_quality(self, url: str) -> float:
        """Assess the quality of a business website.

        Checks for responsiveness, content quality, and basic SEO.

        Args:
            url: Website URL to assess.

        Returns:
            Quality score from 0.0 (poor) to 1.0 (excellent).
        """
        score = 0.0

        try:
            response = self.session.get(url, timeout=self.timeout)
            if response.status_code != 200:
                return 0.1

            soup = BeautifulSoup(response.text, "html.parser")

            # Check for title tag
            if soup.title and soup.title.string:
                score += 0.15

            # Check for meta description
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                score += 0.15

            # Check for responsive viewport meta tag
            viewport = soup.find("meta", attrs={"name": "viewport"})
            if viewport:
                score += 0.15

            # Check for sufficient content (at least 200 words)
            text_content = soup.get_text(separator=" ", strip=True)
            word_count = len(text_content.split())
            if word_count > 200:
                score += 0.15
            elif word_count > 50:
                score += 0.1

            # Check for contact information
            if any(
                keyword in text_content.lower()
                for keyword in ["contact", "phone", "email", "call"]
            ):
                score += 0.1

            # Check for social media links
            social_domains = [
                "facebook.com",
                "instagram.com",
                "twitter.com",
                "linkedin.com",
            ]
            links = soup.find_all("a", href=True)
            has_social = any(
                any(domain in link["href"] for domain in social_domains)
                for link in links
            )
            if has_social:
                score += 0.15

            # Check for SSL (https)
            if url.startswith("https"):
                score += 0.15

        except requests.RequestException as e:
            logger.debug(f"Could not access website {url}: {e}")
            return 0.1

        return min(score, 1.0)

    def _calculate_needs_score(
        self, lead: ScrapedLead, enrichment: EnrichmentResult
    ) -> float:
        """Calculate how much a business might need ABEtworks services.

        Higher score means greater need for services.

        Args:
            lead: The scraped lead data.
            enrichment: Current enrichment results.

        Returns:
            Needs score from 0.0 (low need) to 1.0 (high need).
        """
        score = 0.0

        # No website is the strongest signal
        if not enrichment.has_website:
            score += 0.4
        elif enrichment.website_quality_score < 0.5:
            # Poor website quality
            score += 0.3
        elif enrichment.website_quality_score < 0.7:
            score += 0.15

        # Low rating suggests they could benefit from better online presence
        if lead.rating is not None:
            if lead.rating < 3.0:
                score += 0.2
            elif lead.rating < 4.0:
                score += 0.1

        # Few reviews might mean low online visibility
        if lead.user_ratings_total is not None:
            if lead.user_ratings_total < 10:
                score += 0.2
            elif lead.user_ratings_total < 30:
                score += 0.1

        # Small/local businesses are better targets
        if lead.category and any(
            cat in (lead.category or "").lower()
            for cat in ["restaurant", "salon", "clinic", "gym", "shop", "cafe"]
        ):
            score += 0.1

        return min(score, 1.0)

    @staticmethod
    def _build_details(lead: ScrapedLead, enrichment: EnrichmentResult) -> str:
        """Build a human-readable details summary.

        Args:
            lead: The scraped lead data.
            enrichment: Current enrichment results.

        Returns:
            Details string summarizing the enrichment findings.
        """
        parts = []

        if not enrichment.has_website:
            parts.append("No website found - strong candidate for web development")
        elif enrichment.website_quality_score < 0.5:
            parts.append(
                f"Website quality is poor ({enrichment.website_quality_score:.1f}/1.0)"
                " - could benefit from redesign"
            )
        else:
            parts.append(
                f"Website quality: {enrichment.website_quality_score:.1f}/1.0"
            )

        if lead.rating is not None:
            parts.append(f"Google rating: {lead.rating}/5.0")

        if lead.user_ratings_total is not None:
            parts.append(f"Total reviews: {lead.user_ratings_total}")

        parts.append(f"Needs score: {enrichment.needs_score:.2f}/1.0")

        return "; ".join(parts)

    def enrich_and_serialize(self, lead: ScrapedLead) -> str:
        """Enrich a lead and return JSON string for storage.

        Args:
            lead: ScrapedLead to enrich.

        Returns:
            JSON string of enrichment data suitable for lead.enrichment_data field.
        """
        result = self.enrich_lead(lead)
        data = lead.to_lead_kwargs()
        enrichment_existing = json.loads(data.get("enrichment_data", "{}"))
        enrichment_existing.update(result.to_dict())
        return json.dumps(enrichment_existing)
