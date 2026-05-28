"""Tests for the campaigns module (festival calendar and scheduler)."""

from datetime import date, datetime, time, timedelta

import pytest

from lead_agent.campaigns.festivals import Festival, FestivalCalendar
from lead_agent.campaigns.scheduler import (
    CampaignScheduler,
    CampaignStatus,
    DripCampaign,
    FollowUpStep,
    IST_UTC_OFFSET,
    ScheduledMessage,
)


# =============================================================================
# FestivalCalendar Tests
# =============================================================================


class TestFestivalCalendar:
    """Tests for FestivalCalendar class."""

    def test_init_with_defaults(self):
        """Calendar initializes with default Indian festivals."""
        cal = FestivalCalendar()
        festivals = cal.all_festivals
        assert len(festivals) > 0
        # Check some key festivals exist
        names = [f.name for f in festivals]
        assert "Diwali" in names
        assert "Holi" in names
        assert "Independence Day" in names
        assert "Republic Day" in names
        assert "Navratri" in names
        assert "Ganesh Chaturthi" in names
        assert "Raksha Bandhan" in names

    def test_init_with_custom_festivals(self):
        """Calendar initializes with custom festival list."""
        custom = [
            Festival(
                name="Test Festival",
                date=date(2025, 6, 1),
                greeting="Happy Test!",
                discount_theme="Test Sale",
            )
        ]
        cal = FestivalCalendar(festivals=custom)
        assert len(cal.all_festivals) == 1
        assert cal.all_festivals[0].name == "Test Festival"

    def test_get_upcoming_returns_correct_range(self):
        """get_upcoming returns festivals within the specified window."""
        festivals = [
            Festival(
                name="Soon",
                date=date(2025, 1, 10),
                greeting="Hi",
                discount_theme="Sale",
            ),
            Festival(
                name="Later",
                date=date(2025, 3, 1),
                greeting="Hello",
                discount_theme="Deal",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        upcoming = cal.get_upcoming(days_ahead=30, from_date=date(2025, 1, 1))
        assert len(upcoming) == 1
        assert upcoming[0].name == "Soon"

    def test_get_upcoming_empty_when_no_festivals(self):
        """get_upcoming returns empty list when no festivals in range."""
        festivals = [
            Festival(
                name="Far Away",
                date=date(2025, 12, 31),
                greeting="Hi",
                discount_theme="Sale",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        upcoming = cal.get_upcoming(days_ahead=30, from_date=date(2025, 1, 1))
        assert len(upcoming) == 0

    def test_get_next_festival(self):
        """get_next_festival returns the nearest upcoming festival."""
        festivals = [
            Festival(
                name="First",
                date=date(2025, 2, 1),
                greeting="Hi",
                discount_theme="Sale",
            ),
            Festival(
                name="Second",
                date=date(2025, 3, 1),
                greeting="Hello",
                discount_theme="Deal",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        next_f = cal.get_next_festival(from_date=date(2025, 1, 15))
        assert next_f is not None
        assert next_f.name == "First"

    def test_get_next_festival_none_when_all_past(self):
        """get_next_festival returns None when all festivals are past."""
        festivals = [
            Festival(
                name="Past",
                date=date(2024, 1, 1),
                greeting="Hi",
                discount_theme="Sale",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        next_f = cal.get_next_festival(from_date=date(2025, 1, 1))
        assert next_f is None

    def test_add_custom_event(self):
        """add_custom_event adds a new custom festival."""
        cal = FestivalCalendar(festivals=[])
        event = cal.add_custom_event(
            name="Business Anniversary",
            event_date=date(2025, 5, 15),
            greeting="Celebrating 5 years!",
            discount_theme="Anniversary Sale",
        )
        assert event.name == "Business Anniversary"
        assert event.category == "custom"
        assert len(cal.all_festivals) == 1

    def test_add_custom_event_default_greeting(self):
        """add_custom_event uses default greeting when not specified."""
        cal = FestivalCalendar(festivals=[])
        event = cal.add_custom_event(
            name="Launch Day",
            event_date=date(2025, 6, 1),
        )
        assert "Launch Day" in event.greeting
        assert "Launch Day" in event.discount_theme

    def test_get_greeting_for_festival(self):
        """get_greeting_for_festival returns correct greeting."""
        festivals = [
            Festival(
                name="Diwali",
                date=date(2025, 10, 20),
                greeting="Happy Diwali!",
                discount_theme="Diwali Sale",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        greeting = cal.get_greeting_for_festival("Diwali")
        assert greeting == "Happy Diwali!"

    def test_get_greeting_case_insensitive(self):
        """get_greeting_for_festival is case insensitive."""
        festivals = [
            Festival(
                name="Holi",
                date=date(2025, 3, 14),
                greeting="Happy Holi!",
                discount_theme="Holi Sale",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        assert cal.get_greeting_for_festival("holi") == "Happy Holi!"
        assert cal.get_greeting_for_festival("HOLI") == "Happy Holi!"

    def test_get_greeting_not_found(self):
        """get_greeting_for_festival returns None for unknown festival."""
        cal = FestivalCalendar(festivals=[])
        assert cal.get_greeting_for_festival("Unknown") is None

    def test_get_discount_theme(self):
        """get_discount_theme returns correct theme."""
        festivals = [
            Festival(
                name="Navratri",
                date=date(2025, 10, 2),
                greeting="Happy Navratri!",
                discount_theme="Navratri Festive Offers",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        theme = cal.get_discount_theme("Navratri")
        assert theme == "Navratri Festive Offers"

    def test_get_discount_theme_not_found(self):
        """get_discount_theme returns None for unknown festival."""
        cal = FestivalCalendar(festivals=[])
        assert cal.get_discount_theme("Unknown") is None

    def test_days_until_festival(self):
        """days_until returns correct count."""
        festivals = [
            Festival(
                name="Event",
                date=date(2025, 1, 31),
                greeting="Hi",
                discount_theme="Sale",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        days = cal.days_until("Event", from_date=date(2025, 1, 1))
        assert days == 30

    def test_days_until_not_found(self):
        """days_until returns None for unknown festival."""
        cal = FestivalCalendar(festivals=[])
        assert cal.days_until("Unknown") is None

    def test_get_festivals_by_category(self):
        """get_festivals_by_category filters correctly."""
        cal = FestivalCalendar()
        national = cal.get_festivals_by_category("national")
        assert all(f.category == "national" for f in national)
        assert len(national) >= 2  # Republic Day, Independence Day

    def test_all_festivals_sorted_by_date(self):
        """all_festivals returns festivals in chronological order."""
        festivals = [
            Festival(
                name="Later",
                date=date(2025, 6, 1),
                greeting="Hi",
                discount_theme="Sale",
            ),
            Festival(
                name="Earlier",
                date=date(2025, 1, 1),
                greeting="Hello",
                discount_theme="Deal",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        all_f = cal.all_festivals
        assert all_f[0].name == "Earlier"
        assert all_f[1].name == "Later"


# =============================================================================
# CampaignScheduler Tests
# =============================================================================


class TestCampaignScheduler:
    """Tests for CampaignScheduler class."""

    def test_init_defaults(self):
        """Scheduler initializes with default settings."""
        scheduler = CampaignScheduler()
        assert scheduler.daily_send_limit == 50
        assert scheduler.business_start == time(9, 0)
        assert scheduler.business_end == time(19, 0)

    def test_is_business_hours_weekday_morning(self):
        """is_business_hours returns True during IST business hours."""
        scheduler = CampaignScheduler()
        # 10 AM IST on a Wednesday = 4:30 AM UTC
        # Wednesday 2025-01-15 at 04:30 UTC = 10:00 IST
        dt = datetime(2025, 1, 15, 4, 30)  # Wednesday
        assert scheduler.is_business_hours(dt) is True

    def test_is_business_hours_weekday_evening(self):
        """is_business_hours returns True during IST evening business hours."""
        scheduler = CampaignScheduler()
        # 6 PM IST = 12:30 PM UTC
        dt = datetime(2025, 1, 15, 12, 30)  # Wednesday
        assert scheduler.is_business_hours(dt) is True

    def test_is_business_hours_too_early(self):
        """is_business_hours returns False before 9 AM IST."""
        scheduler = CampaignScheduler()
        # 7 AM IST = 1:30 AM UTC
        dt = datetime(2025, 1, 15, 1, 30)  # Wednesday
        assert scheduler.is_business_hours(dt) is False

    def test_is_business_hours_too_late(self):
        """is_business_hours returns False after 7 PM IST."""
        scheduler = CampaignScheduler()
        # 8 PM IST = 2:30 PM UTC
        dt = datetime(2025, 1, 15, 14, 30)  # Wednesday
        assert scheduler.is_business_hours(dt) is False

    def test_is_business_hours_sunday(self):
        """is_business_hours returns False on Sunday."""
        scheduler = CampaignScheduler()
        # Sunday 2025-01-19 at 10 AM IST = 4:30 AM UTC
        dt = datetime(2025, 1, 19, 4, 30)  # Sunday
        assert scheduler.is_business_hours(dt) is False

    def test_can_send_under_limit(self):
        """can_send returns True when under daily limit."""
        scheduler = CampaignScheduler(daily_send_limit=10)
        assert scheduler.can_send() is True

    def test_can_send_at_limit(self):
        """can_send returns False when at daily limit."""
        scheduler = CampaignScheduler(daily_send_limit=2)
        scheduler.record_send()
        scheduler.record_send()
        assert scheduler.can_send() is False

    def test_record_send_increments(self):
        """record_send increments the daily counter."""
        scheduler = CampaignScheduler(daily_send_limit=10)
        assert scheduler.can_send() is True
        for _ in range(10):
            scheduler.record_send()
        assert scheduler.can_send() is False

    def test_create_drip_campaign(self):
        """create_drip_campaign creates a campaign with 4 messages."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 15, 4, 30)  # Wednesday 10 AM IST
        campaign = scheduler.create_drip_campaign(
            lead_id=1,
            lead_name="Test Lead",
            channel="email",
            start_time=start,
        )
        assert campaign.lead_id == 1
        assert campaign.lead_name == "Test Lead"
        assert campaign.status == CampaignStatus.SCHEDULED
        assert len(campaign.messages) == 4

    def test_drip_campaign_sequence(self):
        """Drip campaign has correct step sequence."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 15, 4, 30)  # Wednesday 10 AM IST
        campaign = scheduler.create_drip_campaign(
            lead_id=1, start_time=start
        )
        steps = [m.step for m in campaign.messages]
        assert steps == [
            FollowUpStep.INITIAL_REACH,
            FollowUpStep.FOLLOW_UP,
            FollowUpStep.VALUE_OFFER,
            FollowUpStep.FESTIVAL_WISH,
        ]

    def test_drip_campaign_timing(self):
        """Drip campaign messages are scheduled at appropriate intervals."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 15, 4, 30)  # Wednesday 10 AM IST
        campaign = scheduler.create_drip_campaign(
            lead_id=1, start_time=start
        )
        # First message is at start
        assert campaign.messages[0].scheduled_at >= start
        # Each subsequent message is after the previous
        for i in range(1, len(campaign.messages)):
            assert campaign.messages[i].scheduled_at > campaign.messages[i - 1].scheduled_at

    def test_get_due_messages(self):
        """get_due_messages returns messages past their scheduled time."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)

        # Check at the exact start time
        due = scheduler.get_due_messages(as_of=start)
        assert len(due) == 1
        assert due[0].step == FollowUpStep.INITIAL_REACH

    def test_get_due_messages_all_due(self):
        """get_due_messages returns all due messages when far enough in future."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)

        # Check 30 days later
        future = start + timedelta(days=30)
        due = scheduler.get_due_messages(as_of=future)
        assert len(due) == 4

    def test_mark_sent(self):
        """mark_sent updates message and campaign state."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        campaign = scheduler.create_drip_campaign(lead_id=1, start_time=start)

        msg = campaign.messages[0]
        scheduler.mark_sent(msg)
        assert msg.sent is True
        assert msg.sent_at is not None

    def test_campaign_completes_when_all_sent(self):
        """Campaign status changes to COMPLETED when all messages are sent."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        campaign = scheduler.create_drip_campaign(lead_id=1, start_time=start)

        for msg in campaign.messages:
            scheduler.mark_sent(msg)

        assert campaign.status == CampaignStatus.COMPLETED

    def test_pause_campaign(self):
        """pause_campaign changes status to PAUSED."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)

        assert scheduler.pause_campaign(1) is True
        campaign = scheduler.get_campaign(1)
        assert campaign.status == CampaignStatus.PAUSED

    def test_pause_campaign_not_found(self):
        """pause_campaign returns False for non-existent campaign."""
        scheduler = CampaignScheduler()
        assert scheduler.pause_campaign(999) is False

    def test_resume_campaign(self):
        """resume_campaign changes status from PAUSED to SCHEDULED."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)

        scheduler.pause_campaign(1)
        assert scheduler.resume_campaign(1) is True
        campaign = scheduler.get_campaign(1)
        assert campaign.status == CampaignStatus.SCHEDULED

    def test_resume_campaign_not_paused(self):
        """resume_campaign returns False if not paused."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)
        assert scheduler.resume_campaign(1) is False

    def test_cancel_campaign(self):
        """cancel_campaign changes status to CANCELLED."""
        scheduler = CampaignScheduler()
        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)

        assert scheduler.cancel_campaign(1) is True
        campaign = scheduler.get_campaign(1)
        assert campaign.status == CampaignStatus.CANCELLED

    def test_cancel_campaign_not_found(self):
        """cancel_campaign returns False for non-existent campaign."""
        scheduler = CampaignScheduler()
        assert scheduler.cancel_campaign(999) is False

    def test_schedule_festival_campaign(self):
        """schedule_festival_campaign creates messages for multiple leads."""
        festivals = [
            Festival(
                name="Diwali",
                date=date(2025, 10, 20),
                greeting="Happy Diwali!",
                discount_theme="Diwali Sale",
            ),
        ]
        cal = FestivalCalendar(festivals=festivals)
        scheduler = CampaignScheduler(festival_calendar=cal)

        messages = scheduler.schedule_festival_campaign(
            lead_ids=[1, 2, 3],
            festival_name="Diwali",
            channel="whatsapp",
        )
        assert len(messages) == 3
        assert all(m.template == "festival_wish" for m in messages)
        assert all(m.channel == "whatsapp" for m in messages)
        assert all(m.step == FollowUpStep.FESTIVAL_WISH for m in messages)

    def test_schedule_festival_campaign_unknown(self):
        """schedule_festival_campaign returns empty for unknown festival."""
        scheduler = CampaignScheduler(
            festival_calendar=FestivalCalendar(festivals=[])
        )
        messages = scheduler.schedule_festival_campaign(
            lead_ids=[1, 2], festival_name="Unknown"
        )
        assert len(messages) == 0

    def test_active_campaigns_count(self):
        """active_campaigns_count reflects scheduled campaigns."""
        scheduler = CampaignScheduler()
        assert scheduler.active_campaigns_count == 0

        start = datetime(2025, 1, 10, 4, 30)
        scheduler.create_drip_campaign(lead_id=1, start_time=start)
        assert scheduler.active_campaigns_count == 1

        scheduler.create_drip_campaign(lead_id=2, start_time=start)
        assert scheduler.active_campaigns_count == 2

        scheduler.cancel_campaign(1)
        assert scheduler.active_campaigns_count == 1

    def test_next_business_slot_during_hours(self):
        """next_business_slot returns current time if in business hours."""
        scheduler = CampaignScheduler()
        # Wednesday 10 AM IST = 4:30 AM UTC
        dt = datetime(2025, 1, 15, 4, 30)
        slot = scheduler.next_business_slot(dt)
        assert slot == dt

    def test_next_business_slot_after_hours(self):
        """next_business_slot returns next day start if after business hours."""
        scheduler = CampaignScheduler()
        # Wednesday 8 PM IST = 2:30 PM UTC
        dt = datetime(2025, 1, 15, 14, 30)
        slot = scheduler.next_business_slot(dt)
        # Should be next day 9 AM IST = 3:30 AM UTC
        assert slot > dt
        # Verify it's during business hours
        assert scheduler.is_business_hours(slot) is True

    def test_next_business_slot_skips_sunday(self):
        """next_business_slot skips Sunday."""
        scheduler = CampaignScheduler()
        # Saturday 8 PM IST = 2:30 PM UTC (2025-01-18 is Saturday)
        dt = datetime(2025, 1, 18, 14, 30)
        slot = scheduler.next_business_slot(dt)
        # Should skip Sunday and land on Monday
        ist_slot = slot + IST_UTC_OFFSET
        assert ist_slot.weekday() == 0  # Monday
