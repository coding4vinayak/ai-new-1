"""LeadStore class providing CRUD operations for lead management."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from lead_agent.database.models import Base, Campaign, Interaction, Lead


class LeadStore:
    """Handles all database CRUD operations for leads, interactions, and campaigns."""

    def __init__(self, database_url: str = "sqlite:///leads.db"):
        self.engine = create_engine(database_url, echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def init_db(self) -> None:
        """Initialize the database by creating all tables."""
        Base.metadata.create_all(self.engine)

    def _get_session(self) -> Session:
        """Create and return a new database session."""
        return self.SessionLocal()

    def add_lead(
        self,
        business_name: str,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        address: Optional[str] = None,
        category: Optional[str] = None,
        source: Optional[str] = None,
        notes: Optional[str] = None,
        enrichment_data: Optional[str] = None,
    ) -> Lead:
        """Add a new lead to the database."""
        session = self._get_session()
        try:
            lead = Lead(
                business_name=business_name,
                phone=phone,
                email=email,
                address=address,
                category=category,
                source=source,
                notes=notes,
                enrichment_data=enrichment_data,
            )
            session.add(lead)
            session.commit()
            session.refresh(lead)
            return lead
        finally:
            session.close()

    def get_lead(self, lead_id: int) -> Optional[Lead]:
        """Get a lead by ID."""
        session = self._get_session()
        try:
            return session.query(Lead).filter(Lead.id == lead_id).first()
        finally:
            session.close()

    def update_lead(self, lead_id: int, **kwargs) -> Optional[Lead]:
        """Update a lead's fields."""
        session = self._get_session()
        try:
            lead = session.query(Lead).filter(Lead.id == lead_id).first()
            if lead is None:
                return None
            for key, value in kwargs.items():
                if hasattr(lead, key):
                    setattr(lead, key, value)
            lead.updated_at = datetime.utcnow()
            session.commit()
            session.refresh(lead)
            return lead
        finally:
            session.close()

    def list_leads_by_status(self, status: str) -> List[Lead]:
        """List all leads with a given status."""
        session = self._get_session()
        try:
            return session.query(Lead).filter(Lead.status == status).all()
        finally:
            session.close()

    def add_interaction(
        self,
        lead_id: int,
        channel: str,
        direction: str,
        message: Optional[str] = None,
        intent: Optional[str] = None,
    ) -> Interaction:
        """Add an interaction record for a lead."""
        session = self._get_session()
        try:
            interaction = Interaction(
                lead_id=lead_id,
                channel=channel,
                direction=direction,
                message=message,
                intent=intent,
            )
            session.add(interaction)
            session.commit()
            session.refresh(interaction)
            return interaction
        finally:
            session.close()

    def get_interactions_for_lead(self, lead_id: int) -> List[Interaction]:
        """Get all interactions for a specific lead."""
        session = self._get_session()
        try:
            return (
                session.query(Interaction)
                .filter(Interaction.lead_id == lead_id)
                .all()
            )
        finally:
            session.close()

    def create_campaign(
        self,
        name: str,
        type: str,
        template: Optional[str] = None,
        scheduled_at: Optional[datetime] = None,
    ) -> Campaign:
        """Create a new campaign."""
        session = self._get_session()
        try:
            campaign = Campaign(
                name=name,
                type=type,
                template=template,
                scheduled_at=scheduled_at,
            )
            session.add(campaign)
            session.commit()
            session.refresh(campaign)
            return campaign
        finally:
            session.close()

    def lead_exists(
        self,
        phone: Optional[str] = None,
        business_name: Optional[str] = None,
        address: Optional[str] = None,
    ) -> bool:
        """Check if a lead already exists by phone or by business_name + address.

        Args:
            phone: Phone number to check.
            business_name: Business name to check (combined with address).
            address: Address to check (combined with business_name).

        Returns:
            True if a matching lead already exists.
        """
        session = self._get_session()
        try:
            # Check by phone if available
            if phone:
                existing = (
                    session.query(Lead).filter(Lead.phone == phone).first()
                )
                if existing:
                    return True

            # Check by business_name + address if both available
            if business_name and address:
                existing = (
                    session.query(Lead)
                    .filter(
                        Lead.business_name == business_name,
                        Lead.address == address,
                    )
                    .first()
                )
                if existing:
                    return True

            return False
        finally:
            session.close()

    def find_lead_by_phone(self, phone: str) -> Optional[Lead]:
        """Find a lead by phone number.

        Args:
            phone: Phone number to search for.

        Returns:
            The Lead if found, None otherwise.
        """
        session = self._get_session()
        try:
            return session.query(Lead).filter(Lead.phone == phone).first()
        finally:
            session.close()

    def find_lead_by_email(self, email: str) -> Optional[Lead]:
        """Find a lead by email address.

        Args:
            email: Email address to search for.

        Returns:
            The Lead if found, None otherwise.
        """
        session = self._get_session()
        try:
            return session.query(Lead).filter(Lead.email == email).first()
        finally:
            session.close()
