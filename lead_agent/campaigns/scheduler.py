"""Campaign scheduler for drip campaigns and timed outreach."""

import logging
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from enum import Enum
from typing import Dict, List, Optional

from lead_agent.campaigns.festivals import FestivalCalendar

logger = logging.getLogger(__name__)

# IST business hours
IST_BUSINESS_START = time(9, 0)   # 9:00 AM IST
IST_BUSINESS_END = time(19, 0)    # 7:00 PM IST
IST_UTC_OFFSET = timedelta(hours=5, minutes=30)


class CampaignStatus(str, Enum):
    """Campaign lifecycle states."""

    DRAFT = "draft"
    SCHEDULED = "scheduled"
    SENDING = "sending"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class FollowUpStep(str, Enum):
    """Steps in a drip/follow-up sequence."""

    INITIAL_REACH = "initial_reach"
    FOLLOW_UP = "follow_up"
    VALUE_OFFER = "value_offer"
    FESTIVAL_WISH = "festival_wish"


@dataclass
class ScheduledMessage:
    """A single scheduled outreach message."""

    lead_id: int
    step: FollowUpStep
    scheduled_at: datetime
    channel: str = "email"  # email or whatsapp
    template: str = ""
    sent: bool = False
    sent_at: Optional[datetime] = None


@dataclass
class DripCampaign:
    """A drip campaign targeting a specific lead."""

    lead_id: int
    lead_name: str = ""
    status: CampaignStatus = CampaignStatus.DRAFT
    messages: List[ScheduledMessage] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)


# Default drip sequence timing (days from start)
DEFAULT_DRIP_SEQUENCE = [
    (FollowUpStep.INITIAL_REACH, 0, "initial_outreach"),
    (FollowUpStep.FOLLOW_UP, 3, "follow_up"),
    (FollowUpStep.VALUE_OFFER, 7, "discount_offer"),
    (FollowUpStep.FESTIVAL_WISH, 14, "festival_wish"),
]


class CampaignScheduler:
    """Schedules and manages outreach campaigns with IST business hour constraints."""

    def __init__(
        self,
        festival_calendar: Optional[FestivalCalendar] = None,
        daily_send_limit: int = 50,
        business_start: time = IST_BUSINESS_START,
        business_end: time = IST_BUSINESS_END,
    ):
        """Initialize the campaign scheduler.

        Args:
            festival_calendar: Festival calendar for scheduling festival campaigns.
            daily_send_limit: Maximum messages to send per day.
            business_start: Start of business hours (IST).
            business_end: End of business hours (IST).
        """
        self.festival_calendar = festival_calendar or FestivalCalendar()
        self.daily_send_limit = daily_send_limit
        self.business_start = business_start
        self.business_end = business_end
        self._campaigns: Dict[int, DripCampaign] = {}
        self._daily_sent_count: int = 0
        self._last_count_reset: Optional[datetime] = None

    def is_business_hours(self, dt: Optional[datetime] = None) -> bool:
        """Check if the given time falls within IST business hours.

        Args:
            dt: Datetime to check (UTC). Defaults to current UTC time.

        Returns:
            True if within IST business hours (9 AM - 7 PM IST), Mon-Sat.
        """
        if dt is None:
            dt = datetime.utcnow()

        # Convert UTC to IST
        ist_time = dt + IST_UTC_OFFSET
        current_time = ist_time.time()
        weekday = ist_time.weekday()  # 0=Monday, 6=Sunday

        # Business hours: Monday to Saturday, 9 AM to 7 PM IST
        if weekday == 6:  # Sunday
            return False

        return self.business_start <= current_time <= self.business_end

    def next_business_slot(self, dt: Optional[datetime] = None) -> datetime:
        """Get the next available business hour slot in UTC.

        Args:
            dt: Starting datetime (UTC). Defaults to current UTC time.

        Returns:
            Next available datetime in UTC within business hours.
        """
        if dt is None:
            dt = datetime.utcnow()

        # If currently in business hours, return now
        if self.is_business_hours(dt):
            return dt

        # Convert to IST to find next business slot
        ist_time = dt + IST_UTC_OFFSET

        # Move to next business day start
        candidate = ist_time.replace(
            hour=self.business_start.hour,
            minute=self.business_start.minute,
            second=0,
            microsecond=0,
        )

        # If past business hours today or it's Sunday, move to next day
        if ist_time.time() >= self.business_end or candidate <= ist_time:
            candidate += timedelta(days=1)

        # Skip Sunday
        while candidate.weekday() == 6:
            candidate += timedelta(days=1)

        # Convert back to UTC
        return candidate - IST_UTC_OFFSET

    def can_send(self) -> bool:
        """Check if we can send another message (within daily limit).

        Returns:
            True if under the daily send limit.
        """
        self._maybe_reset_daily_count()
        return self._daily_sent_count < self.daily_send_limit

    def record_send(self) -> None:
        """Record that a message was sent (increment daily counter)."""
        self._maybe_reset_daily_count()
        self._daily_sent_count += 1

    def _maybe_reset_daily_count(self) -> None:
        """Reset daily count if a new day has started."""
        now = datetime.utcnow()
        if self._last_count_reset is None or now.date() != self._last_count_reset.date():
            self._daily_sent_count = 0
            self._last_count_reset = now

    def create_drip_campaign(
        self,
        lead_id: int,
        lead_name: str = "",
        channel: str = "email",
        start_time: Optional[datetime] = None,
    ) -> DripCampaign:
        """Create a drip campaign for a lead with the default follow-up sequence.

        Sequence: Day 1 initial, Day 3 follow-up, Day 7 value offer, Day 14 festival wish.

        Args:
            lead_id: ID of the lead to target.
            lead_name: Name of the lead.
            channel: Communication channel (email or whatsapp).
            start_time: When to start the campaign (UTC). Defaults to next business slot.

        Returns:
            The created DripCampaign.
        """
        if start_time is None:
            start_time = self.next_business_slot()

        campaign = DripCampaign(lead_id=lead_id, lead_name=lead_name)

        for step, day_offset, template in DEFAULT_DRIP_SEQUENCE:
            scheduled_at = start_time + timedelta(days=day_offset)
            # Ensure each message is scheduled during business hours
            scheduled_at = self.next_business_slot(scheduled_at)

            message = ScheduledMessage(
                lead_id=lead_id,
                step=step,
                scheduled_at=scheduled_at,
                channel=channel,
                template=template,
            )
            campaign.messages.append(message)

        campaign.status = CampaignStatus.SCHEDULED
        self._campaigns[lead_id] = campaign
        logger.info(
            f"Created drip campaign for lead {lead_id} ({lead_name}) "
            f"with {len(campaign.messages)} messages"
        )
        return campaign

    def get_due_messages(self, as_of: Optional[datetime] = None) -> List[ScheduledMessage]:
        """Get all messages that are due to be sent.

        Args:
            as_of: Check messages due as of this time (UTC). Defaults to now.

        Returns:
            List of ScheduledMessage objects ready to send.
        """
        if as_of is None:
            as_of = datetime.utcnow()

        due = []
        for campaign in self._campaigns.values():
            if campaign.status not in (CampaignStatus.SCHEDULED, CampaignStatus.SENDING):
                continue
            for msg in campaign.messages:
                if not msg.sent and msg.scheduled_at <= as_of:
                    due.append(msg)

        return sorted(due, key=lambda m: m.scheduled_at)

    def mark_sent(self, message: ScheduledMessage) -> None:
        """Mark a scheduled message as sent.

        Args:
            message: The message to mark as sent.
        """
        message.sent = True
        message.sent_at = datetime.utcnow()
        self.record_send()

        # Check if campaign is complete
        campaign = self._campaigns.get(message.lead_id)
        if campaign and all(m.sent for m in campaign.messages):
            campaign.status = CampaignStatus.COMPLETED
            logger.info(f"Campaign for lead {message.lead_id} completed")

    def pause_campaign(self, lead_id: int) -> bool:
        """Pause a campaign for a specific lead.

        Args:
            lead_id: ID of the lead whose campaign to pause.

        Returns:
            True if campaign was paused, False if not found.
        """
        campaign = self._campaigns.get(lead_id)
        if campaign is None:
            return False
        campaign.status = CampaignStatus.PAUSED
        logger.info(f"Paused campaign for lead {lead_id}")
        return True

    def resume_campaign(self, lead_id: int) -> bool:
        """Resume a paused campaign.

        Args:
            lead_id: ID of the lead whose campaign to resume.

        Returns:
            True if campaign was resumed, False if not found or not paused.
        """
        campaign = self._campaigns.get(lead_id)
        if campaign is None or campaign.status != CampaignStatus.PAUSED:
            return False
        campaign.status = CampaignStatus.SCHEDULED
        logger.info(f"Resumed campaign for lead {lead_id}")
        return True

    def cancel_campaign(self, lead_id: int) -> bool:
        """Cancel a campaign for a specific lead.

        Args:
            lead_id: ID of the lead whose campaign to cancel.

        Returns:
            True if campaign was cancelled, False if not found.
        """
        campaign = self._campaigns.get(lead_id)
        if campaign is None:
            return False
        campaign.status = CampaignStatus.CANCELLED
        logger.info(f"Cancelled campaign for lead {lead_id}")
        return True

    def get_campaign(self, lead_id: int) -> Optional[DripCampaign]:
        """Get the campaign for a specific lead.

        Args:
            lead_id: ID of the lead.

        Returns:
            The DripCampaign if found, None otherwise.
        """
        return self._campaigns.get(lead_id)

    def schedule_festival_campaign(
        self,
        lead_ids: List[int],
        festival_name: str,
        channel: str = "email",
    ) -> List[ScheduledMessage]:
        """Schedule a festival wish campaign for multiple leads.

        Args:
            lead_ids: List of lead IDs to target.
            festival_name: Name of the festival for the greeting.
            channel: Communication channel.

        Returns:
            List of scheduled messages for this festival campaign.
        """
        greeting = self.festival_calendar.get_greeting_for_festival(festival_name)
        if greeting is None:
            logger.warning(f"Festival '{festival_name}' not found in calendar")
            return []

        messages = []
        base_time = self.next_business_slot()

        for i, lead_id in enumerate(lead_ids):
            # Stagger sends to avoid burst
            send_time = base_time + timedelta(minutes=i * 2)
            send_time = self.next_business_slot(send_time)

            msg = ScheduledMessage(
                lead_id=lead_id,
                step=FollowUpStep.FESTIVAL_WISH,
                scheduled_at=send_time,
                channel=channel,
                template="festival_wish",
            )
            messages.append(msg)

        logger.info(
            f"Scheduled {festival_name} campaign for {len(lead_ids)} leads"
        )
        return messages

    @property
    def active_campaigns_count(self) -> int:
        """Return count of active (non-completed, non-cancelled) campaigns."""
        return sum(
            1 for c in self._campaigns.values()
            if c.status in (CampaignStatus.SCHEDULED, CampaignStatus.SENDING)
        )
