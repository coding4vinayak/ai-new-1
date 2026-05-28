"""Main orchestrator agent that ties all modules together."""

import logging
import time
from enum import Enum
from typing import Dict, List, Optional

from lead_agent.campaigns.festivals import FestivalCalendar
from lead_agent.campaigns.scheduler import CampaignScheduler
from lead_agent.config import Settings
from lead_agent.database.store import LeadStore
from lead_agent.intelligence.conversation_manager import ConversationManager
from lead_agent.knowledge_base import KnowledgeBase
from lead_agent.notifications.owner_notifier import OwnerNotifier
from lead_agent.outreach.email_sender import EmailSender
from lead_agent.outreach.personalizer import MessagePersonalizer
from lead_agent.outreach.whatsapp_sender import WhatsAppSender
from lead_agent.scraper.enricher import LeadEnricher
from lead_agent.scraper.google_maps import GoogleMapsScraper

logger = logging.getLogger(__name__)


class RunMode(str, Enum):
    """Agent operating modes."""

    SCRAPE = "scrape"
    OUTREACH = "outreach"
    NURTURE = "nurture"
    LISTEN = "listen"
    FULL = "full"


class LeadGenAgent:
    """Main orchestrator agent for lead generation and nurturing.

    Ties together all modules: scraping, enrichment, outreach,
    campaign scheduling, conversation management, and notifications.
    """

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize the LeadGenAgent with all sub-modules.

        Args:
            settings: Application settings. Loaded from environment if not provided.
        """
        self.settings = settings or Settings()
        self._initialized = False
        self._running = False

        # Core services (lazy-initialized)
        self._store: Optional[LeadStore] = None
        self._scraper: Optional[GoogleMapsScraper] = None
        self._enricher: Optional[LeadEnricher] = None
        self._email_sender: Optional[EmailSender] = None
        self._whatsapp_sender: Optional[WhatsAppSender] = None
        self._personalizer: Optional[MessagePersonalizer] = None
        self._conversation_manager: Optional[ConversationManager] = None
        self._notifier: Optional[OwnerNotifier] = None
        self._festival_calendar: Optional[FestivalCalendar] = None
        self._campaign_scheduler: Optional[CampaignScheduler] = None
        self._knowledge_base: Optional[KnowledgeBase] = None

    @property
    def store(self) -> LeadStore:
        """Get or create the lead store."""
        if self._store is None:
            self._store = LeadStore(database_url=self.settings.database_url)
        return self._store

    @property
    def scraper(self) -> GoogleMapsScraper:
        """Get or create the Google Maps scraper."""
        if self._scraper is None:
            self._scraper = GoogleMapsScraper(
                api_key=self.settings.google_maps_api_key
            )
        return self._scraper

    @property
    def enricher(self) -> LeadEnricher:
        """Get or create the lead enricher."""
        if self._enricher is None:
            self._enricher = LeadEnricher()
        return self._enricher

    @property
    def email_sender(self) -> EmailSender:
        """Get or create the email sender."""
        if self._email_sender is None:
            self._email_sender = EmailSender(settings=self.settings)
        return self._email_sender

    @property
    def whatsapp_sender(self) -> WhatsAppSender:
        """Get or create the WhatsApp sender."""
        if self._whatsapp_sender is None:
            self._whatsapp_sender = WhatsAppSender(settings=self.settings)
        return self._whatsapp_sender

    @property
    def personalizer(self) -> MessagePersonalizer:
        """Get or create the message personalizer."""
        if self._personalizer is None:
            self._personalizer = MessagePersonalizer(settings=self.settings)
        return self._personalizer

    @property
    def conversation_manager(self) -> ConversationManager:
        """Get or create the conversation manager."""
        if self._conversation_manager is None:
            self._conversation_manager = ConversationManager()
        return self._conversation_manager

    @property
    def notifier(self) -> OwnerNotifier:
        """Get or create the owner notifier."""
        if self._notifier is None:
            self._notifier = OwnerNotifier(settings=self.settings)
        return self._notifier

    @property
    def festival_calendar(self) -> FestivalCalendar:
        """Get or create the festival calendar."""
        if self._festival_calendar is None:
            self._festival_calendar = FestivalCalendar()
        return self._festival_calendar

    @property
    def campaign_scheduler(self) -> CampaignScheduler:
        """Get or create the campaign scheduler."""
        if self._campaign_scheduler is None:
            self._campaign_scheduler = CampaignScheduler(
                festival_calendar=self.festival_calendar
            )
        return self._campaign_scheduler

    @property
    def knowledge_base(self) -> KnowledgeBase:
        """Get or create the knowledge base."""
        if self._knowledge_base is None:
            self._knowledge_base = KnowledgeBase()
        return self._knowledge_base

    def initialize(self) -> None:
        """Initialize the agent and all dependencies."""
        logger.info(f"Initializing {self.settings.business_name} Lead Agent...")
        self.store.init_db()
        self._initialized = True
        logger.info("Agent initialized successfully")

    def run(self, mode: RunMode = RunMode.FULL, loop: bool = False, interval: int = 300) -> None:
        """Run the agent in the specified mode.

        Args:
            mode: Operating mode (scrape, outreach, nurture, listen, full).
            loop: If True, run continuously with the specified interval.
            interval: Seconds between iterations in loop mode.
        """
        if not self._initialized:
            self.initialize()

        self._running = True
        logger.info(f"Starting agent in '{mode.value}' mode (loop={loop})")

        try:
            if loop:
                while self._running:
                    self._execute_mode(mode)
                    logger.info(f"Sleeping {interval}s before next iteration...")
                    time.sleep(interval)
            else:
                self._execute_mode(mode)
        except KeyboardInterrupt:
            logger.info("Agent stopped by user")
        finally:
            self._running = False

    def stop(self) -> None:
        """Stop the agent loop."""
        self._running = False
        logger.info("Agent stop requested")

    def _execute_mode(self, mode: RunMode) -> None:
        """Execute a single iteration of the specified mode.

        Args:
            mode: The mode to execute.
        """
        if mode == RunMode.SCRAPE:
            self._run_scrape()
        elif mode == RunMode.OUTREACH:
            self._run_outreach()
        elif mode == RunMode.NURTURE:
            self._run_nurture()
        elif mode == RunMode.LISTEN:
            self._run_listen()
        elif mode == RunMode.FULL:
            self._run_full()

    def _is_duplicate_lead(self, scraped_lead) -> bool:
        """Check if a scraped lead already exists in the database.

        Checks by phone number or by business_name + address combination.

        Args:
            scraped_lead: A ScrapedLead instance from the scraper.

        Returns:
            True if a matching lead already exists.
        """
        return self.store.lead_exists(
            phone=scraped_lead.phone,
            business_name=scraped_lead.business_name,
            address=scraped_lead.address,
        )

    def _run_scrape(self) -> Dict:
        """Run the scraping pipeline: find and enrich new leads.

        Returns:
            Dict with scraping results summary.
        """
        logger.info("Running scrape mode: finding new leads...")
        results = {"leads_found": 0, "leads_enriched": 0}

        try:
            # Search for leads using configured services
            for service in self.settings.services_list:
                query = f"{service} businesses near me"
                leads = self.scraper.search(query=query, max_results=10)
                results["leads_found"] += len(leads)

                for scraped_lead in leads:
                    # Check for duplicates before inserting
                    if self._is_duplicate_lead(scraped_lead):
                        logger.debug(
                            f"Skipping duplicate lead: {scraped_lead.business_name}"
                        )
                        continue

                    # Store the lead using ScrapedLead's conversion method
                    lead_kwargs = scraped_lead.to_lead_kwargs()
                    lead = self.store.add_lead(**lead_kwargs)
                    logger.info(f"Added lead: {lead.business_name}")
        except Exception as e:
            logger.error(f"Scraping error: {e}")

        logger.info(
            f"Scrape complete: {results['leads_found']} leads found"
        )
        return results

    def _run_outreach(self) -> Dict:
        """Run the outreach pipeline: send initial messages to new leads.

        Returns:
            Dict with outreach results summary.
        """
        logger.info("Running outreach mode: contacting new leads...")
        results = {"emails_sent": 0, "whatsapp_sent": 0}

        # Check if we can send (business hours and daily limit)
        if not self.campaign_scheduler.is_business_hours():
            logger.info("Outside business hours, skipping outreach")
            return results

        if not self.campaign_scheduler.can_send():
            logger.info("Daily send limit reached, skipping outreach")
            return results

        # Get new leads that haven't been contacted
        new_leads = self.store.list_leads_by_status("new")

        for lead in new_leads:
            if not self.campaign_scheduler.can_send():
                break

            # Generate personalized context for the lead
            context = self.personalizer.personalize(lead)

            # Send email if available
            if lead.email:
                try:
                    html_body = self.email_sender.render_template(
                        "initial_outreach.html", context
                    )
                    success = self.email_sender.send_email(
                        to_email=lead.email,
                        subject=f"How we can help {lead.business_name}",
                        html_body=html_body,
                    )
                    if success:
                        results["emails_sent"] += 1
                        self.campaign_scheduler.record_send()
                        self.store.add_interaction(
                            lead_id=lead.id,
                            channel="email",
                            direction="outbound",
                            message="Initial outreach sent",
                        )
                except Exception as e:
                    logger.error(f"Email send error for {lead.business_name}: {e}")

            # Send WhatsApp if phone available
            if lead.phone:
                try:
                    body = self.whatsapp_sender.render_template(
                        "initial_outreach.txt", context
                    )
                    success = self.whatsapp_sender.send_message(
                        to_phone=lead.phone,
                        body=body,
                    )
                    if success:
                        results["whatsapp_sent"] += 1
                        self.campaign_scheduler.record_send()
                        self.store.add_interaction(
                            lead_id=lead.id,
                            channel="whatsapp",
                            direction="outbound",
                            message="Initial outreach sent",
                        )
                except Exception as e:
                    logger.error(f"WhatsApp send error for {lead.business_name}: {e}")

            # Update lead status
            self.store.update_lead(lead.id, status="contacted")

        logger.info(
            f"Outreach complete: {results['emails_sent']} emails, "
            f"{results['whatsapp_sent']} WhatsApp messages sent"
        )
        return results

    def _run_nurture(self) -> Dict:
        """Run the nurture pipeline: process scheduled drip campaigns.

        Returns:
            Dict with nurturing results summary.
        """
        logger.info("Running nurture mode: processing scheduled campaigns...")
        results = {"messages_sent": 0, "campaigns_completed": 0}

        # Check business hours
        if not self.campaign_scheduler.is_business_hours():
            logger.info("Outside business hours, skipping nurture")
            return results

        # Get due messages
        due_messages = self.campaign_scheduler.get_due_messages()

        for msg in due_messages:
            if not self.campaign_scheduler.can_send():
                break

            try:
                lead = self.store.get_lead(msg.lead_id)
                if lead is None:
                    continue

                # Generate personalized context for the lead
                context = self.personalizer.personalize(lead)

                if msg.channel == "email" and lead.email:
                    html_body = self.email_sender.render_template(
                        f"{msg.template}.html", context
                    )
                    self.email_sender.send_email(
                        to_email=lead.email,
                        subject="Following up",
                        html_body=html_body,
                    )
                    self.campaign_scheduler.mark_sent(msg)
                    results["messages_sent"] += 1
                elif msg.channel == "whatsapp" and lead.phone:
                    body = self.whatsapp_sender.render_template(
                        f"{msg.template}.txt", context
                    )
                    self.whatsapp_sender.send_message(
                        to_phone=lead.phone,
                        body=body,
                    )
                    self.campaign_scheduler.mark_sent(msg)
                    results["messages_sent"] += 1
            except Exception as e:
                logger.error(f"Nurture send error: {e}")

        # Check for upcoming festivals and create campaigns
        upcoming = self.festival_calendar.get_upcoming(days_ahead=7)
        for festival in upcoming:
            logger.info(f"Upcoming festival: {festival.name} on {festival.date}")

        logger.info(
            f"Nurture complete: {results['messages_sent']} messages sent"
        )
        return results

    def _run_listen(self) -> None:
        """Run the listen mode: start webhook server for incoming messages."""
        logger.info("Running listen mode: starting webhook server...")
        try:
            import uvicorn

            from lead_agent.webhooks.listener import create_app

            app = create_app(
                settings=self.settings,
                conversation_manager=self.conversation_manager,
                owner_notifier=self.notifier,
            )
            uvicorn.run(app, host="0.0.0.0", port=8000)
        except ImportError:
            logger.error(
                "uvicorn is required for listen mode. "
                "Install with: pip install uvicorn"
            )
        except Exception as e:
            logger.error(f"Webhook server error: {e}")

    def _run_full(self) -> None:
        """Run all modes in sequence: scrape -> outreach -> nurture."""
        logger.info("Running full mode: executing all pipelines...")
        self._run_scrape()
        self._run_outreach()
        self._run_nurture()
        logger.info("Full cycle complete")

    def get_status(self) -> Dict:
        """Get current agent status and statistics.

        Returns:
            Dict with agent status information.
        """
        return {
            "initialized": self._initialized,
            "running": self._running,
            "business_name": self.settings.business_name,
            "services": self.settings.services_list,
            "active_campaigns": self.campaign_scheduler.active_campaigns_count,
            "upcoming_festivals": len(
                self.festival_calendar.get_upcoming(days_ahead=30)
            ),
        }
