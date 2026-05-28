"""Tests for the lead scraper module."""

from unittest.mock import MagicMock, patch

import pytest

from lead_agent.scraper.enricher import EnrichmentResult, LeadEnricher
from lead_agent.scraper.google_maps import GoogleMapsScraper, ScrapedLead
from lead_agent.scraper.search_queries import (
    CATEGORIES,
    CITIES,
    QUERY_TEMPLATES,
    SearchQueryBuilder,
)


# --- ScrapedLead tests ---


class TestScrapedLead:
    """Tests for ScrapedLead dataclass."""

    def test_has_website_true(self):
        lead = ScrapedLead(business_name="Test Biz", website="https://example.com")
        assert lead.has_website is True

    def test_has_website_false_none(self):
        lead = ScrapedLead(business_name="Test Biz", website=None)
        assert lead.has_website is False

    def test_has_website_false_empty(self):
        lead = ScrapedLead(business_name="Test Biz", website="")
        assert lead.has_website is False

    def test_is_high_priority_no_website(self):
        lead = ScrapedLead(
            business_name="Test Biz",
            website=None,
            rating=4.5,
            user_ratings_total=100,
        )
        assert lead.is_high_priority is True

    def test_is_high_priority_low_rating(self):
        lead = ScrapedLead(
            business_name="Test Biz",
            website="https://example.com",
            rating=3.2,
            user_ratings_total=100,
        )
        assert lead.is_high_priority is True

    def test_is_high_priority_few_reviews(self):
        lead = ScrapedLead(
            business_name="Test Biz",
            website="https://example.com",
            rating=4.5,
            user_ratings_total=10,
        )
        assert lead.is_high_priority is True

    def test_is_not_high_priority(self):
        lead = ScrapedLead(
            business_name="Test Biz",
            website="https://example.com",
            rating=4.5,
            user_ratings_total=50,
        )
        assert lead.is_high_priority is False

    def test_to_lead_kwargs(self):
        lead = ScrapedLead(
            business_name="Test Cafe",
            phone="+91 9876543210",
            address="123 Main St, Mumbai",
            category="cafe",
            rating=3.5,
            user_ratings_total=15,
            place_id="ChIJtest123",
        )
        kwargs = lead.to_lead_kwargs()
        assert kwargs["business_name"] == "Test Cafe"
        assert kwargs["phone"] == "+91 9876543210"
        assert kwargs["address"] == "123 Main St, Mumbai"
        assert kwargs["category"] == "cafe"
        assert kwargs["source"] == "google_maps"
        assert "3.5" in kwargs["notes"]
        assert "enrichment_data" in kwargs


# --- GoogleMapsScraper tests ---


class TestGoogleMapsScraper:
    """Tests for GoogleMapsScraper with mocked API."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock googlemaps client."""
        with patch("lead_agent.scraper.google_maps.googlemaps.Client") as mock:
            client_instance = MagicMock()
            mock.return_value = client_instance
            yield client_instance

    @pytest.fixture
    def scraper(self, mock_client):
        """Create a scraper instance with mocked client."""
        scraper = GoogleMapsScraper(api_key="test_api_key")
        scraper.client = mock_client
        return scraper

    def test_search_returns_leads(self, scraper, mock_client):
        mock_client.places.return_value = {
            "results": [
                {
                    "name": "Mumbai Restaurant",
                    "formatted_phone_number": "+91 22 12345678",
                    "formatted_address": "456 Food St, Mumbai",
                    "website": None,
                    "rating": 3.8,
                    "user_ratings_total": 45,
                    "types": ["restaurant", "food", "establishment"],
                    "place_id": "ChIJtest456",
                },
                {
                    "name": "Good Cafe",
                    "formatted_phone_number": "+91 22 87654321",
                    "formatted_address": "789 Cafe Lane, Mumbai",
                    "website": "https://goodcafe.com",
                    "rating": 4.5,
                    "user_ratings_total": 200,
                    "types": ["cafe", "food", "establishment"],
                    "place_id": "ChIJtest789",
                },
            ]
        }

        leads = scraper.search("restaurants in Mumbai")
        assert len(leads) == 2
        assert leads[0].business_name == "Mumbai Restaurant"
        assert leads[0].phone == "+91 22 12345678"
        assert leads[0].website is None
        assert leads[0].rating == 3.8
        assert leads[1].business_name == "Good Cafe"
        assert leads[1].website == "https://goodcafe.com"

    def test_search_empty_results(self, scraper, mock_client):
        mock_client.places.return_value = {"results": []}
        leads = scraper.search("nonexistent business type in nowhere")
        assert leads == []

    def test_search_handles_api_error(self, scraper, mock_client):
        mock_client.places.side_effect = Exception("API Error")
        leads = scraper.search("test query")
        assert leads == []

    def test_search_respects_max_results(self, scraper, mock_client):
        mock_client.places.return_value = {
            "results": [
                {
                    "name": f"Business {i}",
                    "types": ["store"],
                    "place_id": f"id_{i}",
                }
                for i in range(10)
            ]
        }
        leads = scraper.search("shops in Mumbai", max_results=5)
        assert len(leads) == 5

    def test_filter_high_priority(self, scraper):
        leads = [
            ScrapedLead(
                business_name="No Website Biz",
                website=None,
                rating=4.5,
                user_ratings_total=100,
            ),
            ScrapedLead(
                business_name="Good Biz",
                website="https://good.com",
                rating=4.8,
                user_ratings_total=500,
            ),
            ScrapedLead(
                business_name="Low Rating Biz",
                website="https://low.com",
                rating=2.5,
                user_ratings_total=50,
            ),
        ]
        filtered = scraper.filter_high_priority(leads)
        assert len(filtered) == 2
        assert filtered[0].business_name == "No Website Biz"
        assert filtered[1].business_name == "Low Rating Biz"

    def test_search_nearby(self, scraper, mock_client):
        mock_client.places_nearby.return_value = {
            "results": [
                {
                    "name": "Nearby Salon",
                    "vicinity": "Near Main Road",
                    "rating": 3.5,
                    "types": ["beauty_salon", "establishment"],
                    "place_id": "ChIJnearby",
                }
            ]
        }
        leads = scraper.search_nearby(
            location=(19.0760, 72.8777), radius=3000, keyword="salon"
        )
        assert len(leads) == 1
        assert leads[0].business_name == "Nearby Salon"
        assert leads[0].category == "beauty salon"

    def test_get_place_details(self, scraper, mock_client):
        mock_client.place.return_value = {
            "result": {
                "name": "Detailed Business",
                "formatted_phone_number": "+91 9876543210",
                "formatted_address": "Full Address, City",
                "website": "https://detailed.biz",
                "rating": 4.2,
                "user_ratings_total": 75,
                "types": ["gym", "health", "establishment"],
                "place_id": "ChIJdetailed",
            }
        }
        lead = scraper.get_place_details("ChIJdetailed")
        assert lead is not None
        assert lead.business_name == "Detailed Business"
        assert lead.website == "https://detailed.biz"
        assert lead.category == "gym"

    def test_extract_category_skips_generic(self):
        category = GoogleMapsScraper._extract_category(
            ["point_of_interest", "establishment", "restaurant"]
        )
        assert category == "restaurant"

    def test_extract_category_formats_underscores(self):
        category = GoogleMapsScraper._extract_category(
            ["beauty_salon", "establishment"]
        )
        assert category == "beauty salon"

    def test_extract_category_returns_none_for_generic_only(self):
        category = GoogleMapsScraper._extract_category(
            ["point_of_interest", "establishment"]
        )
        assert category is None


# --- LeadEnricher tests ---


class TestLeadEnricher:
    """Tests for LeadEnricher."""

    @pytest.fixture
    def enricher(self):
        return LeadEnricher(timeout=5)

    def test_enrich_lead_no_website(self, enricher):
        lead = ScrapedLead(
            business_name="No Web Biz",
            website=None,
            rating=3.0,
            user_ratings_total=5,
            category="restaurant",
        )
        result = enricher.enrich_lead(lead)
        assert result.has_website is False
        assert result.website_quality_score == 0.0
        assert result.needs_score > 0.5  # Should be high need

    def test_enrich_lead_with_website(self, enricher):
        lead = ScrapedLead(
            business_name="Web Biz",
            website="https://example.com",
            rating=4.5,
            user_ratings_total=100,
        )
        with patch.object(enricher, "_assess_website_quality", return_value=0.8):
            result = enricher.enrich_lead(lead)
        assert result.has_website is True
        assert result.website_quality_score == 0.8
        assert result.needs_score < 0.5  # Should be lower need

    @patch("lead_agent.scraper.enricher.requests.Session.get")
    def test_assess_website_quality_good_site(self, mock_get, enricher):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = """
        <html>
        <head>
            <title>Great Business - Best in Town</title>
            <meta name="description" content="We are the best business in town.">
            <meta name="viewport" content="width=device-width, initial-scale=1">
        </head>
        <body>
            <p>Contact us today for the best service. Call our phone or email us.
            We have been serving customers for over 20 years with dedication and quality.
            Our team of professionals is ready to help you with all your needs.
            </p>
            <a href="https://facebook.com/business">Facebook</a>
        </body>
        </html>
        """
        mock_get.return_value = mock_response

        # Need to access through session
        enricher.session.get = mock_get
        score = enricher._assess_website_quality("https://example.com")
        assert score > 0.5

    @patch("lead_agent.scraper.enricher.requests.Session.get")
    def test_assess_website_quality_bad_site(self, mock_get, enricher):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "<html><body><p>Hello</p></body></html>"
        mock_get.return_value = mock_response

        enricher.session.get = mock_get
        score = enricher._assess_website_quality("http://bad-site.com")
        assert score < 0.5

    @patch("lead_agent.scraper.enricher.requests.Session.get")
    def test_assess_website_quality_unreachable(self, mock_get, enricher):
        from requests.exceptions import ConnectionError

        mock_get.side_effect = ConnectionError("Cannot reach host")
        enricher.session.get = mock_get
        score = enricher._assess_website_quality("https://unreachable.com")
        assert score == 0.1

    def test_calculate_needs_score_high_need(self, enricher):
        lead = ScrapedLead(
            business_name="Needy Biz",
            website=None,
            rating=2.5,
            user_ratings_total=5,
            category="restaurant",
        )
        enrichment = EnrichmentResult(has_website=False, website_quality_score=0.0)
        score = enricher._calculate_needs_score(lead, enrichment)
        assert score >= 0.8

    def test_calculate_needs_score_low_need(self, enricher):
        lead = ScrapedLead(
            business_name="Established Biz",
            website="https://great-site.com",
            rating=4.8,
            user_ratings_total=500,
            category="hotel",
        )
        enrichment = EnrichmentResult(has_website=True, website_quality_score=0.9)
        score = enricher._calculate_needs_score(lead, enrichment)
        assert score < 0.3

    def test_enrich_and_serialize(self, enricher):
        lead = ScrapedLead(
            business_name="Serialize Test",
            website=None,
            rating=3.0,
            user_ratings_total=10,
        )
        result_json = enricher.enrich_and_serialize(lead)
        import json

        data = json.loads(result_json)
        assert "needs_score" in data
        assert "has_website" in data
        assert data["has_website"] is False


# --- SearchQueryBuilder tests ---


class TestSearchQueryBuilder:
    """Tests for SearchQueryBuilder."""

    def test_build_queries_default(self):
        builder = SearchQueryBuilder(
            categories=["restaurant", "salon"],
            cities=["Mumbai", "Delhi"],
        )
        queries = builder.build_queries()
        assert len(queries) == 4
        assert "restaurant in Mumbai" in queries
        assert "salon in Delhi" in queries

    def test_build_queries_custom_template(self):
        builder = SearchQueryBuilder(
            categories=["gym"],
            cities=["Pune"],
        )
        queries = builder.build_queries(template_key="new_business")
        assert queries == ["new gym in Pune"]

    def test_build_queries_invalid_template(self):
        builder = SearchQueryBuilder()
        with pytest.raises(ValueError, match="Unknown template key"):
            builder.build_queries(template_key="nonexistent")

    def test_build_queries_override_categories_and_cities(self):
        builder = SearchQueryBuilder()
        queries = builder.build_queries(
            categories=["bakery"],
            cities=["Jaipur"],
        )
        assert queries == ["bakery in Jaipur"]

    def test_build_single_query(self):
        builder = SearchQueryBuilder()
        query = builder.build_single_query("clinic", "Hyderabad")
        assert query == "clinic in Hyderabad"

    def test_build_single_query_custom_template(self):
        builder = SearchQueryBuilder()
        query = builder.build_single_query(
            "shop", "Chennai", template_key="local_business"
        )
        assert query == "local shop Chennai"

    def test_build_single_query_invalid_template(self):
        builder = SearchQueryBuilder()
        with pytest.raises(ValueError, match="Unknown template key"):
            builder.build_single_query("gym", "Mumbai", template_key="bad_key")

    def test_get_available_templates(self):
        templates = SearchQueryBuilder.get_available_templates()
        assert "category_in_city" in templates
        assert "new_business" in templates
        assert "small_business" in templates
        assert "local_business" in templates

    def test_get_default_categories(self):
        categories = SearchQueryBuilder.get_default_categories()
        assert "restaurant" in categories
        assert "salon" in categories
        assert len(categories) == len(CATEGORIES)

    def test_get_default_cities(self):
        cities = SearchQueryBuilder.get_default_cities()
        assert "Mumbai" in cities
        assert "Delhi" in cities
        assert len(cities) == len(CITIES)

    def test_constants_populated(self):
        assert len(CATEGORIES) > 0
        assert len(CITIES) > 0
        assert len(QUERY_TEMPLATES) > 0
