"""Predefined search query templates for finding potential leads."""

from typing import Dict, List

# Business categories that commonly need digital services
CATEGORIES: List[str] = [
    "restaurant",
    "clinic",
    "shop",
    "gym",
    "salon",
    "spa",
    "hotel",
    "cafe",
    "bakery",
    "pharmacy",
    "dentist",
    "lawyer",
    "accountant",
    "real estate agent",
    "plumber",
    "electrician",
    "mechanic",
    "tutor",
    "yoga studio",
    "pet store",
]

# Target cities for lead generation
CITIES: List[str] = [
    "Mumbai",
    "Delhi",
    "Bangalore",
    "Hyderabad",
    "Chennai",
    "Pune",
    "Ahmedabad",
    "Kolkata",
    "Jaipur",
    "Lucknow",
]

# Query templates for different lead-finding strategies
QUERY_TEMPLATES: Dict[str, str] = {
    "category_in_city": "{category} in {city}",
    "new_business": "new {category} in {city}",
    "small_business": "small {category} near {city}",
    "local_business": "local {category} {city}",
}


class SearchQueryBuilder:
    """Builds search queries from templates, categories, and cities."""

    def __init__(
        self,
        categories: List[str] = None,
        cities: List[str] = None,
    ):
        self.categories = categories or CATEGORIES
        self.cities = cities or CITIES

    def build_queries(
        self,
        template_key: str = "category_in_city",
        categories: List[str] = None,
        cities: List[str] = None,
    ) -> List[str]:
        """Generate search queries from a template for given categories and cities.

        Args:
            template_key: Key from QUERY_TEMPLATES to use.
            categories: Override default categories. Uses instance categories if None.
            cities: Override default cities. Uses instance cities if None.

        Returns:
            List of formatted search query strings.
        """
        template = QUERY_TEMPLATES.get(template_key)
        if template is None:
            raise ValueError(
                f"Unknown template key: {template_key}. "
                f"Available: {list(QUERY_TEMPLATES.keys())}"
            )

        cats = categories or self.categories
        target_cities = cities or self.cities
        queries = []

        for city in target_cities:
            for category in cats:
                queries.append(template.format(category=category, city=city))

        return queries

    def build_single_query(
        self,
        category: str,
        city: str,
        template_key: str = "category_in_city",
    ) -> str:
        """Build a single search query.

        Args:
            category: Business category to search for.
            city: City to search in.
            template_key: Key from QUERY_TEMPLATES to use.

        Returns:
            Formatted search query string.
        """
        template = QUERY_TEMPLATES.get(template_key)
        if template is None:
            raise ValueError(
                f"Unknown template key: {template_key}. "
                f"Available: {list(QUERY_TEMPLATES.keys())}"
            )
        return template.format(category=category, city=city)

    @staticmethod
    def get_available_templates() -> Dict[str, str]:
        """Return all available query templates."""
        return QUERY_TEMPLATES.copy()

    @staticmethod
    def get_default_categories() -> List[str]:
        """Return the default list of business categories."""
        return CATEGORIES.copy()

    @staticmethod
    def get_default_cities() -> List[str]:
        """Return the default list of target cities."""
        return CITIES.copy()
