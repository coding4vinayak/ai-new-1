"""Tests for database models and LeadStore CRUD operations."""

import pytest

from lead_agent.database.models import Base, Campaign, Interaction, Lead
from lead_agent.database.store import LeadStore


@pytest.fixture
def store(tmp_path):
    """Create a LeadStore with an in-memory SQLite database."""
    db_url = f"sqlite:///{tmp_path}/test.db"
    lead_store = LeadStore(database_url=db_url)
    lead_store.init_db()
    return lead_store


class TestLeadCRUD:
    """Tests for Lead CRUD operations."""

    def test_add_lead(self, store):
        """Test adding a new lead."""
        lead = store.add_lead(
            business_name="Test Corp",
            phone="+1234567890",
            email="test@corp.com",
            category="retail",
            source="google_maps",
        )
        assert lead.id is not None
        assert lead.business_name == "Test Corp"
        assert lead.phone == "+1234567890"
        assert lead.status == "new"

    def test_get_lead(self, store):
        """Test retrieving a lead by ID."""
        created = store.add_lead(business_name="Get Test Corp")
        fetched = store.get_lead(created.id)
        assert fetched is not None
        assert fetched.business_name == "Get Test Corp"

    def test_get_lead_not_found(self, store):
        """Test retrieving a non-existent lead."""
        result = store.get_lead(999)
        assert result is None

    def test_update_lead(self, store):
        """Test updating a lead."""
        lead = store.add_lead(business_name="Update Corp")
        updated = store.update_lead(lead.id, status="contacted", notes="Called them")
        assert updated is not None
        assert updated.status == "contacted"
        assert updated.notes == "Called them"

    def test_update_lead_not_found(self, store):
        """Test updating a non-existent lead."""
        result = store.update_lead(999, status="contacted")
        assert result is None

    def test_list_leads_by_status(self, store):
        """Test listing leads filtered by status."""
        store.add_lead(business_name="Lead A")
        store.add_lead(business_name="Lead B")
        lead_c = store.add_lead(business_name="Lead C")
        store.update_lead(lead_c.id, status="contacted")

        new_leads = store.list_leads_by_status("new")
        assert len(new_leads) == 2

        contacted_leads = store.list_leads_by_status("contacted")
        assert len(contacted_leads) == 1
        assert contacted_leads[0].business_name == "Lead C"


class TestInteractionCRUD:
    """Tests for Interaction CRUD operations."""

    def test_add_interaction(self, store):
        """Test adding an interaction to a lead."""
        lead = store.add_lead(business_name="Interact Corp")
        interaction = store.add_interaction(
            lead_id=lead.id,
            channel="email",
            direction="outbound",
            message="Hello, interested in our services?",
            intent="outreach",
        )
        assert interaction.id is not None
        assert interaction.lead_id == lead.id
        assert interaction.channel == "email"
        assert interaction.direction == "outbound"

    def test_get_interactions_for_lead(self, store):
        """Test retrieving all interactions for a lead."""
        lead = store.add_lead(business_name="Multi Interact Corp")
        store.add_interaction(
            lead_id=lead.id, channel="email", direction="outbound", message="Hi"
        )
        store.add_interaction(
            lead_id=lead.id, channel="whatsapp", direction="inbound", message="Reply"
        )

        interactions = store.get_interactions_for_lead(lead.id)
        assert len(interactions) == 2


class TestCampaignCRUD:
    """Tests for Campaign CRUD operations."""

    def test_create_campaign(self, store):
        """Test creating a campaign."""
        campaign = store.create_campaign(
            name="Diwali Special",
            type="festival",
            template="Happy Diwali! Special offer...",
        )
        assert campaign.id is not None
        assert campaign.name == "Diwali Special"
        assert campaign.type == "festival"
        assert campaign.status == "draft"

    def test_create_campaign_with_schedule(self, store):
        """Test creating a scheduled campaign."""
        from datetime import datetime

        scheduled = datetime(2024, 11, 1, 9, 0, 0)
        campaign = store.create_campaign(
            name="November Promo",
            type="promotion",
            template="Special discount this month!",
            scheduled_at=scheduled,
        )
        assert campaign.scheduled_at == scheduled


class TestLeadDeduplication:
    """Tests for lead deduplication via lead_exists."""

    def test_lead_exists_by_phone(self, store):
        """Duplicate detection works by phone number."""
        store.add_lead(business_name="Biz A", phone="+919999999999")
        assert store.lead_exists(phone="+919999999999") is True
        assert store.lead_exists(phone="+918888888888") is False

    def test_lead_exists_by_name_and_address(self, store):
        """Duplicate detection works by business_name + address."""
        store.add_lead(
            business_name="Pizza Palace",
            address="123 Main St, Mumbai",
        )
        assert store.lead_exists(
            business_name="Pizza Palace", address="123 Main St, Mumbai"
        ) is True
        assert store.lead_exists(
            business_name="Pizza Palace", address="456 Other St, Mumbai"
        ) is False

    def test_lead_exists_no_match(self, store):
        """Returns False when neither phone nor name+address match."""
        store.add_lead(business_name="Some Biz", phone="+911111111111")
        assert store.lead_exists(business_name="Other Biz", address="Nowhere") is False

    def test_lead_exists_phone_none(self, store):
        """Does not falsely match when phone is None."""
        store.add_lead(business_name="No Phone Biz", address="Addr")
        assert store.lead_exists(phone=None, business_name="No Phone Biz", address="Addr") is True
        assert store.lead_exists(phone=None, business_name="Unknown", address=None) is False

    def test_find_lead_by_phone(self, store):
        """find_lead_by_phone returns the correct lead."""
        store.add_lead(business_name="Phone Biz", phone="+917777777777")
        found = store.find_lead_by_phone("+917777777777")
        assert found is not None
        assert found.business_name == "Phone Biz"

    def test_find_lead_by_phone_not_found(self, store):
        """find_lead_by_phone returns None when not found."""
        assert store.find_lead_by_phone("+910000000000") is None

    def test_find_lead_by_email(self, store):
        """find_lead_by_email returns the correct lead."""
        store.add_lead(business_name="Email Biz", email="biz@example.com")
        found = store.find_lead_by_email("biz@example.com")
        assert found is not None
        assert found.business_name == "Email Biz"

    def test_find_lead_by_email_not_found(self, store):
        """find_lead_by_email returns None when not found."""
        assert store.find_lead_by_email("nobody@example.com") is None

    def test_add_lead_with_enrichment_data(self, store):
        """add_lead accepts enrichment_data parameter."""
        lead = store.add_lead(
            business_name="Enriched Biz",
            enrichment_data='{"has_website": false}',
        )
        assert lead.enrichment_data == '{"has_website": false}'
