"""Google Maps lead scraper using the Places API."""

import json
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import googlemaps

logger = logging.getLogger(__name__)


@dataclass
class ScrapedLead:
    """Represents a scraped business lead from Google Maps."""

    business_name: str
    phone: Optional[str] = None
    address: Optional[str] = None
    website: Optional[str] = None
    rating: Optional[float] = None
    category: Optional[str] = None
    place_id: Optional[str] = None
    user_ratings_total: Optional[int] = None
    types: List[str] = field(default_factory=list)

    @property
    def has_website(self) -> bool:
        """Check if the business has a website."""
        return self.website is not None and self.website.strip() != ""

    @property
    def is_high_priority(self) -> bool:
        """Determine if this is a high-priority lead (no website or low rating)."""
        no_website = not self.has_website
        low_rating = self.rating is not None and self.rating < 4.0
        few_reviews = (
            self.user_ratings_total is not None and self.user_ratings_total < 20
        )
        return no_website or low_rating or few_reviews

    def to_lead_kwargs(self) -> Dict:
        """Convert to kwargs suitable for LeadStore.add_lead()."""
        enrichment = {
            "website": self.website,
            "rating": self.rating,
            "place_id": self.place_id,
            "user_ratings_total": self.user_ratings_total,
            "types": self.types,
            "has_website": self.has_website,
            "is_high_priority": self.is_high_priority,
        }
        return {
            "business_name": self.business_name,
            "phone": self.phone,
            "address": self.address,
            "category": self.category,
            "source": "google_maps",
            "notes": f"Rating: {self.rating}, Reviews: {self.user_ratings_total}",
            "enrichment_data": json.dumps(enrichment),
        }


class GoogleMapsScraper:
    """Scrapes business leads from Google Maps Places API."""

    def __init__(self, api_key: str):
        """Initialize the scraper with a Google Maps API key.

        Args:
            api_key: Google Maps API key with Places API enabled.
        """
        self.client = googlemaps.Client(key=api_key)

    def search(self, query: str, max_results: int = 20) -> List[ScrapedLead]:
        """Search Google Maps for businesses matching the query.

        Args:
            query: Search query (e.g., 'restaurants in Mumbai').
            max_results: Maximum number of results to return.

        Returns:
            List of ScrapedLead objects.
        """
        leads = []
        try:
            response = self.client.places(query=query)
            results = response.get("results", [])

            for place in results[:max_results]:
                lead = self._parse_place(place)
                if lead:
                    leads.append(lead)

        except Exception as e:
            logger.error(f"Error searching Google Maps for '{query}': {e}")

        return leads

    def search_nearby(
        self,
        location: tuple,
        radius: int = 5000,
        keyword: str = None,
        place_type: str = None,
        max_results: int = 20,
    ) -> List[ScrapedLead]:
        """Search for businesses near a specific location.

        Args:
            location: Tuple of (latitude, longitude).
            radius: Search radius in meters.
            keyword: Optional keyword to filter results.
            place_type: Optional Google place type filter.
            max_results: Maximum number of results to return.

        Returns:
            List of ScrapedLead objects.
        """
        leads = []
        try:
            kwargs = {
                "location": location,
                "radius": radius,
            }
            if keyword:
                kwargs["keyword"] = keyword
            if place_type:
                kwargs["type"] = place_type

            response = self.client.places_nearby(**kwargs)
            results = response.get("results", [])

            for place in results[:max_results]:
                lead = self._parse_place(place)
                if lead:
                    leads.append(lead)

        except Exception as e:
            logger.error(f"Error in nearby search: {e}")

        return leads

    def get_place_details(self, place_id: str) -> Optional[ScrapedLead]:
        """Get detailed information about a specific place.

        Args:
            place_id: Google Maps place ID.

        Returns:
            ScrapedLead with full details, or None if not found.
        """
        try:
            result = self.client.place(
                place_id=place_id,
                fields=[
                    "name",
                    "formatted_phone_number",
                    "formatted_address",
                    "website",
                    "rating",
                    "user_ratings_total",
                    "types",
                    "place_id",
                ],
            )
            place = result.get("result", {})
            if place:
                return ScrapedLead(
                    business_name=place.get("name", "Unknown"),
                    phone=place.get("formatted_phone_number"),
                    address=place.get("formatted_address"),
                    website=place.get("website"),
                    rating=place.get("rating"),
                    user_ratings_total=place.get("user_ratings_total"),
                    types=place.get("types", []),
                    place_id=place.get("place_id"),
                    category=self._extract_category(place.get("types", [])),
                )
        except Exception as e:
            logger.error(f"Error getting place details for '{place_id}': {e}")

        return None

    def filter_high_priority(self, leads: List[ScrapedLead]) -> List[ScrapedLead]:
        """Filter leads to only include high-priority ones.

        High-priority leads are businesses without websites,
        with low ratings, or with few reviews.

        Args:
            leads: List of ScrapedLead objects to filter.

        Returns:
            Filtered list containing only high-priority leads.
        """
        return [lead for lead in leads if lead.is_high_priority]

    def _parse_place(self, place: Dict) -> Optional[ScrapedLead]:
        """Parse a place result dict into a ScrapedLead.

        Args:
            place: Place dict from the Google Maps API response.

        Returns:
            ScrapedLead object, or None if parsing fails.
        """
        try:
            types = place.get("types", [])
            return ScrapedLead(
                business_name=place.get("name", "Unknown"),
                phone=place.get("formatted_phone_number"),
                address=place.get("formatted_address") or place.get("vicinity"),
                website=place.get("website"),
                rating=place.get("rating"),
                user_ratings_total=place.get("user_ratings_total"),
                types=types,
                place_id=place.get("place_id"),
                category=self._extract_category(types),
            )
        except Exception as e:
            logger.error(f"Error parsing place: {e}")
            return None

    @staticmethod
    def _extract_category(types: List[str]) -> Optional[str]:
        """Extract a readable category from Google place types.

        Args:
            types: List of Google place type strings.

        Returns:
            Primary category string, or None.
        """
        # Skip generic types
        skip_types = {"point_of_interest", "establishment", "political", "locality"}
        for t in types:
            if t not in skip_types:
                return t.replace("_", " ")
        return None
